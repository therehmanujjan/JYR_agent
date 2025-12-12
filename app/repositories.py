"""
Data access layer (repositories) for database operations.

Optional: Use this module for additional query logic if needed.
Currently, business logic is primarily in the services/ module.
"""

# Repositories can be added here for more complex queries or DDD patterns
# Example pattern (not needed for MVP):
#
# class ClientRepository:
#     def __init__(self, db: Session):
#         self.db = db
#
#     def find_by_phone(self, phone: str) -> Client:
#         return self.db.query(Client).filter(Client.wa_number == phone).first()
#
# Similar patterns for Request, Offer, Negotiation repositories...

pass
