"""Build cleaned data and print the 12 answers. Run: python run.py"""
import duckdb
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
for block in open('sql/02_questions.sql').read().split('-- Q')[1:]:
    n, q = block.split('\n', 1)
    print(f'\nQ{n}'); print(con.execute(q).df().to_string(index=False))
con.execute("COPY orders TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
