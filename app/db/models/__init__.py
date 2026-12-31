
# Import model modules so SQLAlchemy mappings register on Base.metadata.
# Alembic autogenerate requires these imports to run before reading Base.metadata.
from app.db.models.batch import Batch  # noqa: F401
from app.db.models.credit_note import CreditNote  # noqa: F401
from app.db.models.credit_note_item import CreditNoteItem  # noqa: F401
from app.db.models.customer import Customer  # noqa: F401
from app.db.models.invoice import Invoice  # noqa: F401
from app.db.models.invoice_item import InvoiceItem  # noqa: F401
from app.db.models.product import Product  # noqa: F401
from app.db.models.user import User  # noqa: F401
