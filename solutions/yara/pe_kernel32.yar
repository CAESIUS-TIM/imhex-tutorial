rule pe_kernel32_exitprocess
{
    meta:
        description = "PE importing KERNEL32.dll!ExitProcess"
        author = "ImHex Course"
    strings:
        $mz = { 4D 5A }
        $pe = { 50 45 00 00 }
        $dll = "KERNEL32.dll" ascii nocase
        $func = "ExitProcess" ascii
    condition:
        $mz at 0 and $pe and all of ($dll, $func)
}
