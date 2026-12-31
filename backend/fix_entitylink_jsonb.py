with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/entitylink/domain/models.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace JSONB with JSONBType
content = content.replace('JSONB,', 'JSONBType,')
content = content.replace('mapped_column(JSONB,', 'mapped_column(JSONBType,')

# Add JSONBType import if not present
if 'from invoicetruth.db.types import' not in content:
    content = content.replace(
        'from invoicetruth.db.base import Base',
        'from invoicetruth.db.base import Base\nfrom invoicetruth.db.types import JSONBType'
    )

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/entitylink/domain/models.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')