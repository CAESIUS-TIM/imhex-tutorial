rule rev1_protocol
{
    meta:
        description = "REV1 framed protocol payload"
        author = "ImHex Course"
    strings:
        $magic = "REV1"
    condition:
        $magic at 0 and filesize > 8
}
