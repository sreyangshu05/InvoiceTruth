import os

def fix_file(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except UnicodeDecodeError:
        # Skip binary files
        return False

    original = content

    # Replace JSONB() with JSONBType()
    content = content.replace('JSONB()', 'JSONBType()')

    # Fix imports
    content = content.replace(
        'from sqlalchemy.dialects.postgresql import JSONB, UUID',
        'from sqlalchemy.dialects.postgresql import UUID as PG_UUID'
    )
    content = content.replace(
        'from sqlalchemy.dialects.postgresql import JSONB',
        ''
    )

    # Add import for JSONBType if not present and JSONBType is used
    if 'JSONBType()' in content and 'from invoicetruth.db.types import' not in content:
        # Find the import section and add the import
        if 'from invoicetruth.db.base import Base' in content:
            content = content.replace(
                'from invoicetruth.db.base import Base',
                'from invoicetruth.db.base import Base\nfrom invoicetruth.db.types import JSONBType'
            )
        elif 'from invoicetruth.db.base import' in content:
            content = content.replace(
                'from invoicetruth.db.base import',
                'from invoicetruth.db.base import\nfrom invoicetruth.db.types import JSONBType'
            )

    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    return False


# Process all Python files in the invoicetruth directory
base_path = r'D:/Documents/SPACE CLEAR/InvoiceTruth/backend/src/invoicetruth'

for root, dirs, files in os.walk(base_path):
    for file in files:
        if file.endswith('.py'):
            filepath = os.path.join(root, file)
            try:
                if fix_file(filepath):
                    print(f'Fixed: {filepath}')
            except Exception as e:
                print(f'Error processing {filepath}: {e}')

print('Done')