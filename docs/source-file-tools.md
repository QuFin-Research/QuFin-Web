# Reading the files a source hands over

A new source that delivers a file uses these tools in `services/api/app/connectors/`, not its own
parser. All read in memory, from the standard library only (no spreadsheet package needed).

| Source delivers | Tool | Notes |
|---|---|---|
| `.xlsx`, `.xlsm` | `xlsx_lite` | Streams the sheet XML; refuses a DTD. Cached formula values. |
| `.xls` (Excel 97-2003) | `xls_lite` | OLE2 + BIFF8: strings (with CONTINUE), numbers, RK, formula results. Refuses 1904-based workbooks. Checked on two real Census files. |
| CSV, TSV | `spreadsheet` | UTF-8 with or without BOM; tab or comma found from the text. |
| Any of the above | `spreadsheet.open_table(bytes)` | Finds the format from the bytes, not the name. `Table.sheets()`, `find_sheet(regex)`, `rows(sheet)`. Dates are Excel serials: `serial_to_date`. |
| `.zip`, `.gz` | `archive.Archive`, `archive.read_tables` | Lists and reads members; skips `../` and absolute names; caps member and total size (zip bombs); one nested zip level. `read_tables` yields every table in a zip, a gzip, or a plain file. |
| A large remote zip | `remote_file.RangeFile` | Reads only the members wanted with HTTP range requests, through the source client (request spacing, 403 stop and raw-zone copy still apply). Used for the Bank of England yield archive (39 MB). |

Not supported (add when a source needs it): `.ods`, `.xlsb`, password-protected files, `.7z`/`.rar`,
Excel 5 or older, PDF tables.
