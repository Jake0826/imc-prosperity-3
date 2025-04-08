import pandas as pd
import numpy as np # For NaN handling

def calculate_average_mid_price(file_path: str, target_product: str) -> float | None:
    """
    Calculates the average mid-price for a specific product from a CSV file.

    Args:
        file_path: The path to the semi-colon separated CSV file.
        target_product: The name of the product (e.g., "RAINFOREST_RESIN").

    Returns:
        The calculated average mid-price as a float, or None if calculation fails.
    """
    try:
        # Read the CSV file, specifying the separator
        df = pd.read_csv(file_path, sep=';')
        print(f"Successfully read file: {file_path}")
        print(f"DataFrame shape: {df.shape}")
        # print("DataFrame columns:", df.columns.tolist()) # Uncomment to check columns

        required_columns = ['product', 'bid_price_1', 'ask_price_1']
        if not all(col in df.columns for col in required_columns):
            print(f"Error: CSV file missing one or more required columns: {required_columns}")
            return None

        df['bid_price_1'] = pd.to_numeric(df['bid_price_1'], errors='coerce')
        df['ask_price_1'] = pd.to_numeric(df['ask_price_1'], errors='coerce')

        df.dropna(subset=['product', 'bid_price_1', 'ask_price_1'], inplace=True)

        df_product = df[df['product'] == target_product].copy() # Use .copy() to avoid SettingWithCopyWarning

        if df_product.empty:
            print(f"No valid data found for product: {target_product}")
            return None

        print(f"Found {len(df_product)} valid rows for {target_product}")

     
        valid_spread_mask = df_product['ask_price_1'] > df_product['bid_price_1']
        if not valid_spread_mask.all():
             print(f"Warning: Found { (~valid_spread_mask).sum() } rows with non-positive spread for {target_product}. Excluding them from average.")
             df_product = df_product[valid_spread_mask]

        if df_product.empty:
            print(f"No data with valid positive spread found for product: {target_product}")
            return None

        df_product['calculated_mid_price'] = (df_product['bid_price_1'] + df_product['ask_price_1']) / 2
        average_mid = df_product['calculated_mid_price'].mean()

        return average_mid

    except FileNotFoundError:
        print(f"Error: File not found at {file_path}")
        return None
    except pd.errors.EmptyDataError:
         print(f"Error: File is empty: {file_path}")
         return None
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return None


csv_file_path = 'data/imc_prosperity_3/round0/prices_round_0_day_-2.csv' # <<< PUT YOUR FILE PATH HERE

target = "RAINFOREST_RESIN"
average_price = calculate_average_mid_price(csv_file_path, target)

if average_price is not None:
    print(f"\nCalculated average mid-price for {target}: {average_price:.4f}")
   
else:
    print(f"\nCould not calculate average mid-price for {target}.")

