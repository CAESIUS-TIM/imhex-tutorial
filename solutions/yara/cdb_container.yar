rule cdb_container
{
    meta:
        description = "CDB1 synthetic container used by the course"
        author = "ImHex Course"
    strings:
        $magic = "CDB1"
    condition:
        $magic at 0
}
