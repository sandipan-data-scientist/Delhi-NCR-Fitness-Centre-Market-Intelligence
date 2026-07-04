import pandas as pd
from sulekha_scraper import Files

# # List all location-wise CSV files

files = []
for f in Files:
    files.append(f)

# check for all scraped csv files
print(f"Imported files are called as list : {files}")


# Read and combine all CSV files
df_list = [pd.read_csv(file, encoding="utf-8-sig") for file in files]

master_df = pd.concat(
    df_list,
    ignore_index=True,
    sort=False
)

# Save combined master CSV
master_df.to_csv(
    "Data/raw_masterfile.csv",
    index=False,
    encoding="utf-8-sig"
)

print(f"Raw master file created successfully with {len(master_df)} records.")


