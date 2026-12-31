with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/db/models.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace JSONB with JSONBType
content = content.replace('JSONB,', 'JSONBType,')
content = content.replace('mapped_column(JSONB,', 'mapped_column(JSONBType,')

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/db/models.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')