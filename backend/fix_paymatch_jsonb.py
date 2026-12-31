with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/paymatch/domain/models.py', 'r') as f:
    content = f.read()

# Replace JSONB with JSONBType
content = content.replace('JSONB()', 'JSONBType()')
content = content.replace('from sqlalchemy.dialects.postgresql import JSONB, UUID', 'from sqlalchemy.dialects.postgresql import UUID as PG_UUID')

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/paymatch/domain/models.py', 'w') as f:
    f.write(content)
print('Done')