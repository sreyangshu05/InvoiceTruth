import psycopg

conn = psycopg.connect('postgresql://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth')
cur = conn.cursor()

cur.execute("""
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_name LIKE '%transaction_categor%'
ORDER BY table_name
""")

tables = cur.fetchall()
print('Tables found:')
for t in tables:
    print(f'  {t[0]}')