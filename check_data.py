import duckdb

print(duckdb.sql("SELECT count(*) FROM 'data/raw/mock_aws_cur.csv'").fetchall())
print(duckdb.sql("SELECT count(*) FROM 'data/raw/mock_azure_cost.csv'").fetchall())