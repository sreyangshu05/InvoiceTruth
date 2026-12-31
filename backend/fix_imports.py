with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/discrepancyiq/domain/models.py', 'r') as f:
    content = f.read()

# Fix the UUID import
content = content.replace(
    'from sqlalchemy.dialects.postgresql import UUID as PG_UUID',
    'from sqlalchemy.dialects.postgresql import UUID as PG_UUID\nfrom sqlalchemy.dialects.postgresql import UUID'
)

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/discrepancyiq/domain/models.py', 'w') as f:
    f.write(content)
print('Done')