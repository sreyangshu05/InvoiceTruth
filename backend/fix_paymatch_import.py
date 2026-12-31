with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/paymatch/domain/models.py', 'r') as f:
    content = f.read()

# Add JSONBType import
content = content.replace(
    'from invoicetruth.db.base import Base',
    'from invoicetruth.db.base import Base\nfrom invoicetruth.db.types import JSONBType'
)

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/paymatch/domain/models.py', 'w') as f:
    f.write(content)
print('Done')