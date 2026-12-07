csv.read<Sale>(x delimiter="\t") | Reads tab-delimited input into Sale records. | none | 5
csv.format(dicts columns=["name" "price"]) | Formats the dictionaries as CSV using name and price as the output columns in that order. | Unclear whether the option also controls the header row or how missing keys are handled. | 5
csv.format(sales header=false) | Formats the sales as CSV without emitting a header row. | none | 5
csv.read<Sale>(x header=false) | Reads Sale records from input with no header row. | The mapping from column positions to fields is implicit. | 5
csv.read<Sale>(x separator="\t") | Reads Sale records using tabs to separate fields. | Separator could refer to record boundaries. | 4
csv.read<Sale>(x has_header=false) | Reads Sale records while treating the first row as data. | The mapping from column positions to fields is implicit. | 5
csv.dicts(x headers=["name" "price"]) | Reads CSV rows as dictionaries using name and price as keys for the first and second columns. | Unclear whether an existing header row gets skipped or becomes data. | 4
CsvError.column | Identifies the column where a CSV read error occurred. | Could be a column number, a column name, or a character position within the line. | 4
CsvError.field | Identifies the field involved in a CSV read error. | Could be the record field name, its position, or the offending input value. | 3
csv.dicts(x columns=["name" "price"]) | Reads CSV rows as dictionaries containing only the name and price columns. | The list might instead supply keys for headerless input. | 3
csv.CsvError | Names the CSV read error type in the csv module. | none | 5
CsvError.column_name | Gives the name of the CSV column involved in the read error. | Unclear whether the name comes from the input header or the target type. | 5
CsvError.header | Gives the CSV header associated with the read error. | Could be the whole header row, one header cell, or a flag indicating a header error. | 2
csv.read<Sale>(x headers=false) | Reads Sale records from input without a header row. | The plural could suggest toggling a list of column names. | 4
