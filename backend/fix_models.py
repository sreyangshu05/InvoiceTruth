with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/discrepancyiq/domain/models.py', 'r') as f:
    content = f.read()

# Rename evidence_mappings table to discrepancyiq_evidence_mappings to avoid conflict
content = content.replace('__tablename__ = "evidence_mappings"', '__tablename__ = "discrepancyiq_evidence_mappings"')

with open(r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth/discrepancyiq/domain/models.py', 'w') as f:
    f.write(content)
print('Done')