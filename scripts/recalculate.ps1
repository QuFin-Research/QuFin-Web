# Opens a workbook in Excel, calculates it and saves it, so its totals can be read and checked.
#   powershell -File scripts/recalculate.ps1 "C:\path\file.xlsx"
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
$file = (Resolve-Path -LiteralPath $Path).Path
$excel = New-Object -ComObject Excel.Application
try {
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $book = $excel.Workbooks.Open($file)
    if ($book.ReadOnly) { throw "$file is open elsewhere; close it first" }
    $excel.CalculateFull()
    $book.Save()
    $book.Close($false)
    "calculated $file"
}
finally {
    $excel.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
