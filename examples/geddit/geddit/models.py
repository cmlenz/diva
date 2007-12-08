from datetime import datetime
from couchdb.schema import Document, Schema, \
                           TextField, DateTimeField, ListField, DictField


class Link(Document):
    username = TextField()
    url = TextField()
    title = TextField()
    time = DateTimeField(default=datetime.now)

    comments = ListField(DictField(Schema.build(
        username = TextField(),
        content = TextField(),
        time = DateTimeField(default=datetime.now)
    )))
