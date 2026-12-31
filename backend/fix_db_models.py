with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/db/models.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the UUID import
content = content.replace(
    'from sqlalchemy.dialects.postgresql import JSONB, UUID',
    'from sqlalchemy.dialects.postgresql import UUID as PG_UUID\nfrom sqlalchemy.dialects.postgresql import UUID'
)

# Also add JSONBType import if needed
if 'JSONBType()' in content and 'from invoicetruth.db.types import' not in content:
    content = content.replace(
        'from invoicetruth.db.base import Base',
        'from invoicetruth.db.base import Base\nfrom invoicetruth.db.types import JSONBType'
    )

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/db/models.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')