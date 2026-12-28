#include <Python.h>
#include <jni.h>

static JavaVM *vm;
static jclass host;
static jmethodID invoke;
static PyObject *dispatch;

static jbyteArray bytes(JNIEnv *env, PyObject *value) {
    Py_ssize_t n;
    const char *s = PyUnicode_AsUTF8AndSize(value, &n);
    if (!s || n > INT32_MAX) return NULL;
    jbyteArray result = (*env)->NewByteArray(env, n);
    if (result) (*env)->SetByteArrayRegion(env, result, 0, n, (const jbyte *)s);
    return result;
}

static PyObject *unicode(JNIEnv *env, jbyteArray data) {
    jsize n = (*env)->GetArrayLength(env, data);
    jbyte *s = (*env)->GetByteArrayElements(env, data, NULL);
    if (!s) return PyErr_NoMemory();
    PyObject *result = PyUnicode_DecodeUTF8((char *)s, n, "strict");
    (*env)->ReleaseByteArrayElements(env, data, s, JNI_ABORT);
    return result;
}

static PyObject *callback(PyObject *self, PyObject *arg) {
    JNIEnv *env;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK)
        return PyErr_Format(PyExc_RuntimeError, "Thread sem JVM");
    jbyteArray request = bytes(env, arg);
    if (!request) return PyErr_NoMemory();
    jbyteArray reply = (*env)->CallStaticObjectMethod(env, host, invoke, request);
    (*env)->DeleteLocalRef(env, request);
    if ((*env)->ExceptionCheck(env)) {
        (*env)->ExceptionClear(env);
        return PyErr_Format(PyExc_RuntimeError, "Erro no callback Android");
    }
    if (!reply) return PyErr_NoMemory();
    PyObject *value = unicode(env, reply);
    (*env)->DeleteLocalRef(env, reply);
    return value;
}

static PyMethodDef transport = {"invoke", callback, METH_O, NULL};

static void fail(JNIEnv *env, const char *message) {
    if (Py_IsInitialized() && PyErr_Occurred()) {
        PyObject *error = PyErr_GetRaisedException();
        PyObject *text = PyObject_Str(error);
        if (text) message = PyUnicode_AsUTF8(text);
        (*env)->ThrowNew(env, (*env)->FindClass(env, "java/lang/IllegalStateException"), message);
        Py_XDECREF(text);
        Py_DECREF(error);
    } else {
        (*env)->ThrowNew(env, (*env)->FindClass(env, "java/lang/IllegalStateException"), message);
    }
}

JNIEXPORT void JNICALL Java_org_pymtiger_demo_TigerApp_boot(JNIEnv *env, jclass cls, jstring home) {
    (*env)->GetJavaVM(env, &vm);
    host = (*env)->NewGlobalRef(env, cls);
    invoke = (*env)->GetStaticMethodID(env, cls, "invoke", "([B)[B");
    if (!invoke) {
        fail(env, "JNI indisponivel");
        return;
    }
    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);
    config.write_bytecode = 0;
    config.site_import = 0;
    const char *root = (*env)->GetStringUTFChars(env, home, NULL);
    PyStatus status = PyConfig_SetBytesString(&config, &config.home, root);
    (*env)->ReleaseStringUTFChars(env, home, root);
    if (!PyStatus_Exception(status)) status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) {
        fail(env, status.err_msg ? status.err_msg : "CPython");
        return;
    }
    PyObject *bridge = PyImport_ImportModule("tiger_bridge");
    PyObject *send = bridge ? PyCFunction_New(&transport, NULL) : NULL;
    if (send) dispatch = PyObject_CallMethod(bridge, "connect", "O", send);
    Py_XDECREF(send);
    Py_XDECREF(bridge);
    if (!dispatch) fail(env, "tiger_bridge");
    PyEval_SaveThread();
}

JNIEXPORT jbyteArray JNICALL Java_org_pymtiger_demo_TigerApp_send(JNIEnv *env, jclass cls, jbyteArray input) {
    PyGILState_STATE gil = PyGILState_Ensure();
    PyObject *arg = unicode(env, input);
    PyObject *reply = arg ? PyObject_CallOneArg(dispatch, arg) : NULL;
    jbyteArray result = reply ? bytes(env, reply) : NULL;
    if (!result) fail(env, "Falha Python");
    Py_XDECREF(arg);
    Py_XDECREF(reply);
    PyGILState_Release(gil);
    return result;
}
