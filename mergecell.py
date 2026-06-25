import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

# Sample data (unsorted)
data = {
    "Field1": ["address1", "address2", "city", "zip", "other_field", "state", "countryID"],
    "Field2": ["address/city/state/country"] * 4 + ["another remark"] + ["address/city/state/country"] * 2,
    "Field3": ["address/city/state/country"] * 4 + ["another remark"] + ["address/city/state/country"] * 2
}

# Create DataFrame and sort by Field2 and Field3 to group similar remarks together
df = pd.DataFrame(data).sort_values(by=["Field2", "Field3"], ignore_index=True)

# Export sorted data to Excel
file_path = "output.xlsx"
df.to_excel(file_path, index=False)

# Load workbook and select the active worksheet
wb = load_workbook(file_path)
ws = wb.active

# Identify rows with the same remark to merge
merge_start = None  # Track the first row to merge
prev_value = None  # Track previous cell value
start_row = 2  # Excel row (header is row 1)
col_letters = [get_column_letter(2), get_column_letter(3)]  # Columns B and C (Field2, Field3)

for row in range(start_row, len(df) + start_row):
    cell_value = ws[f"{col_letters[0]}{row}"].value  # Check Field2 values

    if cell_value == prev_value:
        if merge_start is None:
            merge_start = row - 1  # Mark the start of merging
    else:
        if merge_start is not None:
            # Merge both columns
            for col in col_letters:
                ws.merge_cells(f"{col}{merge_start}:{col}{row-1}")
            merge_start = None  # Reset merge start
    prev_value = cell_value  # Update previous value

# If the last group is still open, merge it
if merge_start is not None:
    for col in col_letters:
        ws.merge_cells(f"{col}{merge_start}:{col}{len(df) + 1}")

# Save workbook
wb.save(file_path)
print(f"Excel file saved as {file_path} with sorted and selectively merged cells in Field2 and Field3.")
