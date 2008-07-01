# -*- coding: utf-8 -*-

from datetime import datetime
from couchdb.schema import Document, Schema, \
                           TextField, DateTimeField, ListField, DictField


class Link(Document):
    username = TextField()
    url = TextField()
    title = TextField()
    time = DateTimeField()

    comments = ListField(DictField(Schema.build(
        username = TextField(),
        content = TextField(),
        time = DateTimeField()
    )))
