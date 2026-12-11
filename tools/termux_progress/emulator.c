/* Test-only bridge to the installed Termux emulator in a new Android ART VM. */
#include <arpa/inet.h>
#include <jvmti.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define J(method, ...) (*env)->method(env, __VA_ARGS__)

static void packet(const void *bytes, uint32_t length) {
    uint32_t net = htonl(length);
    if (fwrite(&net, sizeof(net), 1, stdout) != 1 ||
        (length && fwrite(bytes, 1, length, stdout) != length)) _exit(2);
}

static void exception(JNIEnv *env) {
    if ((*env)->ExceptionCheck(env)) {
        (*env)->ExceptionDescribe(env);
        _exit(1);
    }
}

/* dalvikvm has no Android app logging service. Only its diagnostic sink is
 * stubbed. The APK owns every terminal escape, resize, cell and device reply. */
static jint discard_log(JNIEnv *env, jclass cls, jint buf, jint priority, jstring tag, jstring msg) {
    (void)env; (void)cls; (void)buf; (void)priority; (void)tag; (void)msg;
    return 0;
}

typedef struct {
    jclass emulator;
    jmethodID create, append, resize, screen, history, line, style, fg, bg, effect, bytes, read;
    jobject session, client, replies, term;
    jstring utf8;
    int columns, rows;
} Probe;

static int bind_apk(JNIEnv *env, Probe *p) {
#define CLASS(var, name) jclass var = J(FindClass, name); if (!var) return 0
#define METHOD(dest, cls, name, sig) dest = J(GetMethodID, cls, name, sig); if (!dest) return 0
#define STATIC(dest, cls, name) dest = J(GetStaticMethodID, cls, name, "(J)I"); if (!dest) return 0
    CLASS(emulator, "com/termux/terminal/TerminalEmulator");
    CLASS(buffer, "com/termux/terminal/TerminalBuffer");
    CLASS(style, "com/termux/terminal/TextStyle");
    CLASS(session, "com/termux/terminal/TerminalSession");
    CLASS(queue, "com/termux/terminal/ByteQueue");
    CLASS(client, "com/termux/shared/termux/terminal/TermuxTerminalSessionClientBase");
    CLASS(log, "android/util/Log");
    CLASS(string, "java/lang/String");
    p->emulator = emulator;
    METHOD(p->create, emulator, "<init>", "(Lcom/termux/terminal/TerminalOutput;IIIILjava/lang/Integer;Lcom/termux/terminal/TerminalSessionClient;)V");
    METHOD(p->append, emulator, "append", "([BI)V");
    METHOD(p->resize, emulator, "resize", "(IIII)V");
    METHOD(p->screen, emulator, "getScreen", "()Lcom/termux/terminal/TerminalBuffer;");
    METHOD(p->history, buffer, "getActiveTranscriptRows", "()I");
    METHOD(p->line, buffer, "getSelectedText", "(IIII)Ljava/lang/String;");
    METHOD(p->style, buffer, "getStyleAt", "(II)J");
    STATIC(p->fg, style, "decodeForeColor");
    STATIC(p->bg, style, "decodeBackColor");
    STATIC(p->effect, style, "decodeEffect");
    METHOD(p->bytes, string, "getBytes", "(Ljava/lang/String;)[B");
    p->utf8 = J(NewStringUTF, "UTF-8");

    /* A session object with a real ByteQueue sinks replies. Its constructor
     * (which launches a shell) is deliberately never called. */
    jmethodID new_queue;
    METHOD(new_queue, queue, "<init>", "(I)V");
    METHOD(p->read, queue, "read", "([BZ)I");
    jfieldID client_field = J(GetFieldID, session, "mClient", "Lcom/termux/terminal/TerminalSessionClient;");
    if (!client_field) return 0;
    jfieldID queue_field = J(GetFieldID, session, "mTerminalToProcessIOQueue", "Lcom/termux/terminal/ByteQueue;");
    if (!queue_field) return 0;
    jfieldID pid_field = J(GetFieldID, session, "mShellPid", "I");
    if (!pid_field) return 0;
    p->session = J(AllocObject, session);
    p->client = J(AllocObject, client);
    p->replies = J(NewObject, queue, new_queue, 65536);
    J(SetObjectField, p->session, client_field, p->client);
    J(SetObjectField, p->session, queue_field, p->replies);
    J(SetIntField, p->session, pid_field, 1); /* Enables writes to the queue. */
    JNINativeMethod sink = {"println_native", "(IILjava/lang/String;Ljava/lang/String;)I", (void *)discard_log};
    return J(RegisterNatives, log, &sink, 1) == JNI_OK;
}

static void screen_lines(JNIEnv *env, Probe *p, jobject buffer, int include_history) {
    int previous = include_history ? J(CallIntMethod, buffer, p->history) : 0;
    uint32_t count = htonl((uint32_t)(p->rows + previous));
    packet(&count, sizeof(count));
    for (int row = -previous; row < p->rows; row++) {
        jstring line = J(CallObjectMethod, buffer, p->line, 0, row, p->columns - 1, row);
        exception(env);
        jbyteArray bytes = J(CallObjectMethod, line, p->bytes, p->utf8);
        exception(env);
        jbyte *content = J(GetByteArrayElements, bytes, NULL);
        packet(content, J(GetArrayLength, bytes));
        J(ReleaseByteArrayElements, bytes, content, JNI_ABORT);
        J(DeleteLocalRef, bytes);
        J(DeleteLocalRef, line);
    }
}

static void row_styles(JNIEnv *env, Probe *p, jobject buffer, int row) {
    jclass style = J(FindClass, "com/termux/terminal/TextStyle");
    uint32_t *result = calloc((size_t)p->columns * 3, sizeof(*result));
    if (!result) _exit(2);
    for (int col = 0; col < p->columns; col++) {
        jlong cell = J(CallLongMethod, buffer, p->style, row, col);
        result[3*col] = htonl((uint32_t)J(CallStaticIntMethod, style, p->fg, cell));
        result[3*col+1] = htonl((uint32_t)J(CallStaticIntMethod, style, p->bg, cell));
        result[3*col+2] = htonl((uint32_t)J(CallStaticIntMethod, style, p->effect, cell));
    }
    exception(env);
    packet(result, p->columns * 3 * sizeof(*result));
    free(result);
    J(DeleteLocalRef, style);
}

static void feed(JNIEnv *env, Probe *p, size_t size, jbyteArray replies) {
    jbyte *data = malloc(size ? size : 1);
    if (!data || fread(data, 1, size, stdin) != size) _exit(2);
    jbyteArray bytes = J(NewByteArray, (jsize)size);
    J(SetByteArrayRegion, bytes, 0, (jsize)size, data);
    free(data);
    J(CallVoidMethod, p->term, p->append, bytes, (jsize)size);
    exception(env);
    J(DeleteLocalRef, bytes);
    int length = J(CallIntMethod, p->replies, p->read, replies, JNI_FALSE);
    exception(env);
    jbyte *reply = J(GetByteArrayElements, replies, NULL);
    packet(reply, length > 0 ? (uint32_t)length : 0);
    J(ReleaseByteArrayElements, replies, reply, JNI_ABORT);
}

static void serve(jvmtiEnv *vm, JNIEnv *env, jthread thread) {
    (void)vm; (void)thread;
    Probe p = {0};
    if (!bind_apk(env, &p)) {
        (*env)->ExceptionDescribe(env);
        _exit(77);
    }
    jbyteArray replies = J(NewByteArray, 65536);
    packet("READY", 5);
    fflush(stdout);
    char *line = NULL;
    size_t capacity = 0;
    while (getline(&line, &capacity, stdin) >= 0) {
        char op = line[0];
        if (op == 'N' || op == 'R') {
            if (sscanf(line + 1, "%d %d", &p.columns, &p.rows) != 2) _exit(2);
            if (op == 'N') {
                if (p.term) J(DeleteLocalRef, p.term);
                p.term = J(NewObject, p.emulator, p.create, p.session, p.columns, p.rows, 8, 16, NULL, p.client);
            } else {
                J(CallVoidMethod, p.term, p.resize, p.columns, p.rows, 8, 16);
            }
            exception(env);
            packet(NULL, 0);
        } else if (op == 'F') {
            feed(env, &p, strtoul(line + 1, NULL, 10), replies);
        } else if (op == 'L' || op == 'S') {
            jobject buffer = J(CallObjectMethod, p.term, p.screen);
            if (op == 'L') screen_lines(env, &p, buffer, atoi(line + 1));
            else row_styles(env, &p, buffer, atoi(line + 1));
            J(DeleteLocalRef, buffer);
        } else {
            _exit(2);
        }
        exception(env);
        fflush(stdout);
    }
    _exit(0);
}

JNIEXPORT jint JNICALL Agent_OnLoad(JavaVM *vm, char *options, void *reserved) {
    (void)options; (void)reserved;
    jvmtiEnv *tools;
    if ((*vm)->GetEnv(vm, (void **)&tools, JVMTI_VERSION_1_2) != JNI_OK) return JNI_ERR;
    jvmtiEventCallbacks callbacks = {0};
    callbacks.VMInit = serve;
    if ((*tools)->SetEventCallbacks(tools, &callbacks, sizeof(callbacks)) != JNI_OK) return JNI_ERR;
    return (*tools)->SetEventNotificationMode(tools, JVMTI_ENABLE, JVMTI_EVENT_VM_INIT, NULL) == JNI_OK ? JNI_OK : JNI_ERR;
}
