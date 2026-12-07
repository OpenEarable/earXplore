import os
import sys
import numpy as np
import pandas as pd
import re
import ast

from google import genai
from google.genai import types

import time
from sklearn.metrics.pairwise import cosine_similarity


# data.csv holds only the annotations; Abstract, Authors and Keywords come from the BibTeX
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bibtex_metadata import load_study_data
# Sorted by ID, so the matrices keep their row and column order whatever the CSV order is
df = load_study_data().sort_values('ID', ignore_index=True)

## DATABASE SIMILARITY RECOMPUTE

# Function to transform values based on partial matches
def transform_value(value):
    if pd.isna(value):
        return np.nan
    
    # Convert to string to ensure we can perform string operations
    value_str = str(value).lower()
    
    # Check for patterns
    if re.search(r'\byes\b', value_str):
        return 1.0
    elif re.search(r'\bno\b', value_str):
        return 0.0
    elif re.search(r'\blow\b', value_str):
        return 0.0
    elif re.search(r'\bmedium\b', value_str):
        return 0.5
    elif re.search(r'\bhigh\b', value_str):
        return 1.0
    elif re.search(r'\bvisual attention\b', value_str):
        return 0.5
    elif re.search(r'\bpartly\b', value_str):
        return 0.5
    elif re.search(r'\bn\/a\b', value_str) or value_str == 'n/a':
        return np.nan
    else:
        return np.nan

# Create a function to calculate similarity between two studies
def calculate_similarity(row1, row2, numeric_columns, string_columns):
    similarity = 0
    total_features = 0
    
    # Handle numerical columns with absolute difference
    for col in numeric_columns:
        if col in row1 and col in row2:
            # Skip if the column is 'ID'
            if col == 'ID':
                continue
                
            # Get the values
            val1 = row1[col]
            val2 = row2[col]
            
            # Calculate similarity based on absolute difference
            if pd.isna(val1) or pd.isna(val2):
                # If either value is NaN, use maximum difference
                similarity += 0  # 1-1=0 (using 1 as max difference)
            else:
                # Otherwise calculate absolute difference and invert (1-diff)
                # Since values are normalized to [0,1], the difference is also [0,1]
                similarity += 1 - abs(val1 - val2)
            
            total_features += 1
    
    # Handle string/multi-value columns with adjusted Jaccard similarity
    for col in string_columns:
        if col in row1 and col in row2:
            # Skip if the column is 'ID'
            if col == 'ID':
                continue
                
            # Get the values and convert to sets
            # Handle NaN, empty strings, etc.
            val1 = row1[col]
            val2 = row2[col]
            
            if pd.isna(val1) or pd.isna(val2) or val1 == '' or val2 == '':
                similarity += 0  # No similarity if either is empty/NaN
            else:
                # Convert to lowercase before splitting
                # Split by common separators like comma, semicolon, etc.
                # and convert to sets
                set1 = set(str(val1).lower().split(','))
                set2 = set(str(val2).lower().split(','))
                
                # Calculate intersection length
                intersection_len = len(set1.intersection(set2))
                
                # Calculate adjusted Jaccard similarity
                denominator = (len(set1) * len(set2))**0.5
                if denominator > 0:
                    similarity += intersection_len / denominator
                else:
                    similarity += 0
                    
            total_features += 1
    
    # Return average similarity across all features
    if total_features > 0:
        return similarity / total_features
    else:
        return 0
        

# Assign column types for calculation
single_value_columns = [
    'Sensing_PANEL_No Additional Sensing', 'Interaction_PANEL_Hands-Free', 'Interaction_PANEL_Eyes-Free',
    'Interaction_PANEL_Adaptation of the Interaction Detection Algorithm to User',
    'Study_PANEL_Elicitation Study',
    'Study_PANEL_Usability Evaluations',
    'Study_PANEL_Cognitive Load Evaluations',
    'Study_PANEL_Social Acceptability of Interactions Evaluations',
    'Device_PANEL_Real-Time Processing', 'Device_PANEL_On-Device Processing'
]

multi_value_and_string_columns = [
    'Location', 'Input Body Part', 'Gesture', 'Sensing_PANEL_Sensors', 'Interaction_PANEL_Resolution',
    'Study_PANEL_Evaluation of Settings',
    'Study_PANEL_Evaluation of User-Related Conditions',
    'Study_PANEL_Evaluation of Environment-Related Conditions',
    'Study_PANEL_Evaluation of Device-Related Conditions',
    'Device_PANEL_Earphone Type', 'Device_PANEL_Development Stage', 'Device_PANEL_Device Model',
    'Motivations_PANEL_Motivations',
    'Applications_PANEL_Intended Applications', 'Keywords'
]

numerical_columns_log_transformed = [
    'Interaction_PANEL_Number of Selected Gestures'
]

performance_metric_columns = [
    'Interaction_PANEL_Accuracy of Interaction Detection (User-Dependent)',
    'Interaction_PANEL_Accuracy of Interaction Detection (User-Independent)',
    'Interaction_PANEL_F1-Score of Interaction Detection (User-Dependent)',
    'Interaction_PANEL_F1-Score of Interaction Detection (User-Independent)',
]

single_value_columns_special_treatment = ['Interaction_PANEL_Possible on One Ear']

# Function to extract and normalize performance metric values (e.g. "97 (N=2)" -> 0.97)
def extract_performance_value(value):
    if pd.isna(value):
        return np.nan
    value_str = str(value).strip()
    if value_str == 'N/A':
        return np.nan
    base = value_str.split('(')[0].strip()
    try:
        return float(base) / 100.0  # Normalize percentage to [0, 1]
    except ValueError:
        return np.nan

# Recode values for later calculations
df_transformed = df.copy()
df_transformed = df_transformed.drop(columns=['Main Author', 'Year', 'Study Link', 'Abstract', 'Title', 'Authors'])

# Apply the transformation to each column in single_value_columns
for col in single_value_columns:
    if col in df_transformed.columns:
        df_transformed[col] = df_transformed[col].apply(transform_value)
        
# Apply min-max scaling using pandas
for col in numerical_columns_log_transformed:
    if col in df_transformed.columns:
        # Apply natural log transformation
        df_transformed[col] = np.log(df_transformed[col]+1) # Adding 1 to avoid log(0)
        df_transformed[col] = (df_transformed[col] - df_transformed[col].min()) / (df_transformed[col].max() - df_transformed[col].min())
        
# Transform the special treatment column
for col in single_value_columns_special_treatment:
    if col in df_transformed.columns:
        # Define a mapping dictionary for exact matching
        special_mapping = {
            'Yes': 1.0,
            'Yes (Performance Loss)': 0.5,
            'No': 0.0,
            'N/A': np.nan
        }
        
        # Apply the mapping directly
        df_transformed[col] = df_transformed[col].map(special_mapping)

# Extract and normalize performance metric values
for col in performance_metric_columns:
    if col in df_transformed.columns:
        df_transformed[col] = df_transformed[col].apply(extract_performance_value)

# Get all numeric columns
numeric_cols = (
    numerical_columns_log_transformed +
    single_value_columns +
    single_value_columns_special_treatment +
    performance_metric_columns
)


# Create empty similarity matrix
study_ids = df_transformed['ID'].tolist()
n_studies = len(study_ids)
similarity_matrix = pd.DataFrame(np.zeros((n_studies, n_studies)), 
                              index=study_ids, 
                              columns=study_ids)

# Calculate pairwise similarities
for i, id1 in enumerate(study_ids):
    row1 = df_transformed.loc[df_transformed['ID'] == id1].iloc[0]
    
    # For diagonal elements (self-similarity)
    similarity_matrix.loc[id1, id1] = 1.0
    
    # For upper triangular matrix
    for j in range(i+1, n_studies):
        id2 = study_ids[j]
        row2 = df_transformed.loc[df_transformed['ID'] == id2].iloc[0]
        
        # Calculate similarity
        sim = calculate_similarity(row1, row2, numeric_cols, multi_value_and_string_columns)
        
        # Fill both upper and lower triangular parts
        similarity_matrix.loc[id1, id2] = sim
        similarity_matrix.loc[id2, id1] = sim  # Symmetric matrix

# Calculate the mean and standard deviation of similarity values, excluding the diagonal
similarity_values = []
n = similarity_matrix.shape[0]
for i in range(n):
    for j in range(n):
        if i != j:  # Skip diagonal elements
            similarity_values.append(similarity_matrix.iloc[i, j])
            
mean_similarity = float(np.mean(similarity_values))
std_similarity = float(np.std(similarity_values))

# Create a new matrix with values in standard deviation units
similarity_matrix_std = (similarity_matrix.astype(float) - mean_similarity) / std_similarity
np.fill_diagonal(similarity_matrix_std.values, np.nan)

# Save the std similarity matrix to a CSV file
similarity_matrix_std.to_csv('datasets/database_similarity/normalized_database_similarity.csv')


## ABSTRACT SIMILARITY RECOMPUTE

def standard_normalize(df):
    # Compute mean and standard deviation, ignoring NaN values
    mean_val = np.nanmean(df.values)
    std_val = np.nanstd(df.values)
    
    # Avoid division by zero
    if std_val == 0:
        return df
    
    # Create a copy to avoid modifying the original
    result = df.copy()
    
    # Apply normalization only to non-NaN values
    mask = ~np.isnan(df.values)
    result.values[mask] = (df.values[mask] - mean_val) / std_val
    
    return result


# Assuming df_data_dimensions has a column 'Gemini-Embedding' with string representations of lists
def convert_string_to_list(embedding_str):
    try:
        if isinstance(embedding_str, str):
            # Convert string representation to actual list
            return ast.literal_eval(embedding_str)
        else:
            # Already in correct format
            return embedding_str
    except (ValueError, SyntaxError):
        # Handle malformed strings
        print(f"Error parsing: {embedding_str[:30]}...")
        return []
    

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY)

def get_gemini_embeddings(abstract):
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=abstract,
        config=types.EmbedContentConfig(task_type="CLUSTERING")  # see here: https://ai.google.dev/gemini-api/docs/embeddings?hl=de
    )
    if not result.embeddings:
        raise ValueError("No embeddings returned from API.")
    return result.embeddings[0].values

abstract_embeddings_df = pd.read_csv('datasets/abstract_similarity/data_with_embeddings.csv')
abstract_embeddings_df['Gemini-Embedding'] = abstract_embeddings_df['Gemini-Embedding'].apply(convert_string_to_list)
ids_with_embeddings = abstract_embeddings_df['ID'].to_numpy(dtype=int)
dataset_ids = df['ID'].to_numpy(dtype=int)
missing_ids = dataset_ids[~np.isin(dataset_ids, ids_with_embeddings)]
print(f'Missing IDs {missing_ids}')

new_rows = []

for missing_id in missing_ids:
    match = df.loc[df['ID'] == missing_id]
    if not match.empty:
        abstract = match['Abstract'].values[0]
        embedding = get_gemini_embeddings(abstract)

        new_rows.append({
            'ID': missing_id,
            'Abstract': abstract,
            'Gemini-Embedding': embedding
        })

# Create new DataFrame with the same column structure
new_abstract_embeddings = pd.DataFrame(new_rows, columns=['ID', 'Abstract', 'Gemini-Embedding'])
print(len(new_abstract_embeddings))

# Append to the existing embeddings DataFrame
abstract_embeddings_df = pd.concat([abstract_embeddings_df, new_abstract_embeddings], ignore_index=True)
print(len(abstract_embeddings_df))
abstract_embeddings_df.to_csv('datasets/abstract_similarity/data_with_embeddings.csv')

# Calculate cosine sims again
# 1. Extract embeddings as a list of vectors
embeddings = np.array(abstract_embeddings_df['Gemini-Embedding'].tolist())

# 2. Calculate pairwise cosine similarities
similarity_matrix = cosine_similarity(embeddings)

# 3. Create a DataFrame to store the similarities with paper IDs as indices
paper_ids = abstract_embeddings_df['ID'].tolist()
similarity_df = pd.DataFrame(similarity_matrix, index=paper_ids, columns=paper_ids)
np.fill_diagonal(similarity_df.values, np.nan)
similarity_df.to_csv('datasets/abstract_similarity/abstract_similarity.csv')

# Apply standard normalization
normalized_similarity_df = standard_normalize(similarity_df)
normalized_similarity_df.to_csv('datasets/abstract_similarity/normalized_abstract_similarity.csv')


## Author Connection Update
df_id_authors = df[['ID', 'Authors']].copy()

# Build exact co-author matrix from comma-separated author strings
ids = df_id_authors['ID'].to_numpy(dtype=int)
coauthor_matrix = pd.DataFrame(0, index=ids, columns=ids)

def normalize_name(name: str) -> str:
    # lowercase + collapse internal whitespace
    return ' '.join(name.strip().lower().split())

def to_author_set(value) -> set:
    # Accept list or single comma-separated string
    if isinstance(value, list):
        names = value
    elif isinstance(value, str):
        # split on commas that separate authors
        names = [n for n in (x.strip() for x in value.split(',')) if n]
    else:
        names = []
    return {normalize_name(n) for n in names}

# Map ID -> normalized author set (robust to missing rows)
id_to_authors = {int(row['ID']): to_author_set(row['Authors']) for _, row in df_id_authors.iterrows()}

# Only connect papers sharing at least one EXACT author name (distance == 0)
for idx_i, id_i in enumerate(ids):
    authors_i = id_to_authors.get(id_i, set())
    for id_j in ids[idx_i + 1:]:
        authors_j = id_to_authors.get(id_j, set())
        if authors_i and authors_j and authors_i.intersection(authors_j):
            coauthor_matrix.loc[id_i, id_j] = 1
            coauthor_matrix.loc[id_j, id_i] = 1  # symmetric

coauthor_matrix.to_csv('datasets/interconnections/coauthor_matrix.csv')