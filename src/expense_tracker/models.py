from datetime import datetime
from peewee import *
import os
db_path = os.path.join(r"D:\Prog\Common_Documents\expense_tracker", 'expenses.db')
db = SqliteDatabase(db_path)

class BaseModel(Model):
    class Meta:
        database = db

class Expense(BaseModel):
    date = DateField()
    amount = FloatField()
    description = CharField()
    payment_mode = CharField(default='online')  # 'cash' or 'online'
    category = CharField(null=True)
    created_at = DateTimeField(default=datetime.now)

    class Meta:
        table_name = 'expenses'

def initialize_db():
    db.connect()
    db.create_tables([Expense])
    db.close()