from datetime import datetime
from couchdb.schema import Schema, TextField, DateTimeField, ListField


class Link(Schema):
    username = TextField()
    url = TextField()
    title = TextField()
    time = DateTimeField(default=datetime.now)

    comments = ListField(Schema.with_fields(
        username = TextField(),
        content = TextField(),
        time = DateTimeField(default=datetime.now)
    ))
