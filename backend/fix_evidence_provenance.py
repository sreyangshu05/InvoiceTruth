with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/deliveryproof/domain/models.py', 'r') as f:
    content = f.read()

# Rename evidence_provenance table to deliveryproof_evidence_provenance to avoid conflict
content = content.replace('__tablename__ = "evidence_provenance"', '__tablename__ = "deliveryproof_evidence_provenance"')

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/deliveryproof/domain/models.py', 'w') as f:
    f.write(content)
print('Done')