csv.to_text(dicts header=false columns=["name" "price"]) | Serializes the dictionaries to CSV text in the given column order, with data in the first output line. | none | 5
csv.dicts(p"data.csv" default_headers=["name" "price"]) | Uses the supplied names when the file has no header, treating the first line as data in that case and as a header otherwise. | It is unclear how the function decides whether a header is present. | 3
csv.dicts(p"data.csv" names=["name" "price"]) | Uses the supplied names as dictionary keys and treats the first line as data. | The names might instead replace keys from a header row that is still consumed. | 3
csv.read<Sale>(text) | Reads CSV directly from the string and parses it into Sale records. | The name read alone could suggest that a string is interpreted as a filename. | 4
csv.dicts(p"data.csv" header=["name" "price"]) | Uses the supplied list as the header and treats the first file line as data. | The list could instead rename a header row that is still consumed. | 4
csv.dicts(p"data.csv" header=false columns=["name" "price"]) | Treats the first line as data and uses the supplied column names as dictionary keys. | none | 5
csv.dicts(p"data.csv" field_names=["name" "price"]) | Assigns the supplied field names to columns and treats the first line as data. | The names could instead rename fields after consuming a header row. | 3
csv.read<Sale>(p"sales.csv") | Opens sales.csv and parses its contents into Sale records. | none | 5
