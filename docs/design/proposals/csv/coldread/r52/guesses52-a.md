csv.dicts(p"data.csv" header=false columns=["name" "price"]) | Reads data.csv into dicts with keys name and price. header=false says the first line is data, not a header; columns supplies the keys. | Whether the columns list also applies when the file has a header line (it shouldn't, given header=false). | 4

csv.dicts(p"data.csv" header=["name" "price"]) | Reads data.csv into dicts using the list as the header row. Unclear whether the first line of the file is treated as data or skipped as a header. | header takes a list here but a boolean in the previous call, so it's unclear whether the list replaces the file's first line or is additional. | 2

csv.read<Sale>(text) | Parses the string text as CSV and returns records of type Sale. Unclear whether the first line is a header row matched to Sale's fields or a data row mapped by position. | Whether the first line of text is a header or data; no option says. | 3

csv.read<Sale>(p"sales.csv") | Reads the file sales.csv from the path and parses it as Sale records. Unclear whether the first line is a header or data. | Whether a Path is accepted here as well as a string, and whether the first line is a header; no option says. | 3

csv.dicts(p"data.csv" field_names=["name" "price"]) | Reads data.csv into dicts keyed by name and price. Probably the first line is data, with field_names naming the columns. | field_names could mean either the names to give the columns or a header row to match, so it's unclear whether the file's first line is skipped. | 3

csv.dicts(p"data.csv" names=["name" "price"]) | Reads data.csv into dicts keyed by name and price. Probably the first line is data, with names naming the columns. | Short name is vague: it could mean column names, or a header row to match, so it's unclear whether the first line is skipped. | 3

csv.to_text(dicts header=false columns=["name" "price"]) | Writes the dicts as CSV text with no header line, using only the name and price columns. Here header concerns output, not input, so the first-line question doesn't apply. | Whether columns also orders the output columns, and whether header=false only drops the header line. | 3

csv.dicts(p"data.csv" default_headers=["name" "price"]) | Reads data.csv into dicts. The list is used as the keys only when the file doesn't supply a header, so the first line is probably a header if present. | "default" suggests the file's own header wins, but it's unclear whether the first line is treated as a header or data by default. | 2
