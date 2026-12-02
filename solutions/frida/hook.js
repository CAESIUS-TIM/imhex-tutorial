// Run with: frida -f ./labs/build/frida_target -l solutions/frida/hook.js --no-pause
// or attach to a running process and call rpc.exports? This script is standalone.
const check = Module.getExportByName(null, "check_license");
console.log("[+] check_license at " + check);

Interceptor.attach(check, {
    onEnter(args) {
        const candidate = args[0].isNull() ? "<null>" : args[0].readUtf8String();
        console.log("[+] candidate = " + candidate);
    },
    onLeave(retval) {
        console.log("[+] original return = " + retval.toInt32());
        retval.replace(1);
    }
});
