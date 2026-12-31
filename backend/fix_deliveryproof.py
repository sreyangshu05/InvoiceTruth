with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/deliveryproof/domain/models.py', 'r') as f:
    content = f.read()

# Rename evidence_mappings table to deliveryproof_evidence_mappings to avoid conflict
content = content.replace('__tablename__ = "evidence_mappings"', '__tablename__ = "deliveryproof_evidence_mappings"')

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/deliveryproof/domain/models.py', 'w') as f:
    f.write(content)
print('Done')