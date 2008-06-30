# -*- coding: utf-8 -*-

from datetime import datetime
from itertools import groupby
import re
import unicodedata

from couchdb.schema import Document, Schema, BooleanField, DateTimeField, \
                           IntegerField, TextField, DictField, ListField
from diva import app
from genshi.input import HTML
from genshi.filters import HTMLSanitizer, Transformer
from genshi.util import stripentities


class Post(Document):
    type = TextField()
    slug = TextField()
    title = TextField()
    author = TextField(default='anonymous')
    summary = TextField(default='')
    body = TextField(default='')
    extended = TextField(default='')
    published = DateTimeField()
    updated = DateTimeField()

    tags = ListField(TextField())

    allow_pings = BooleanField(default=False)
    num_pings = IntegerField(default=0)
    allow_comments = BooleanField(default=False)
    num_comments = IntegerField(default=0)

    def atom_id(self):
        host = app.ctxt.request.host
        if ':' in host:
            host = host.split(':', 1)[0]
        return 'tag:%s,%04d-%02d-%02d:%s' % (
            host, self.published.year, self.published.month,
            self.published.day, self.id
        )

    def path(self):
        return ('%04d' % self.published.year,
                '%02d' % self.published.month,
                self.slug)

    def store(self, db, update_timestamp=True):
        self.type = 'Post'
        if not self.slug:
            self.slug = self._make_slug()
        if not self.summary:
            self.summary = self._extract_summary()
        if not self.published:
            self.published = datetime.now()
        if update_timestamp or not self.updated:
            self.updated = datetime.now()
        Document.store(self, db)

    @classmethod
    def all_months(cls):
        return [dt for dt, _ in groupby([
            datetime(row.key[0], row.key[1], 1)
            for row in app.db.view('_view/posts/by_month')
        ])]

    @classmethod
    def all_tags(cls):
        return sorted(set([
            row.key[0] for row in app.db.view('_view/posts/by_tag')
        ]))

    @classmethod
    def by_month(cls, **options):
        return cls.view(app.db, '_view/posts/by_month', **options)

    @classmethod
    def by_slug(cls, **options):
        return cls.view(app.db, '_view/posts/by_slug', **options)

    @classmethod
    def by_tag(cls, **options):
        return cls.view(app.db, '_view/posts/by_tag', **options)

    @classmethod
    def by_time(cls, **options):
        return cls.view(app.db, '_view/posts/by_time', **options)

    def get_reactions(self):
        for row in app.db.view('_view/reactions/by_post') \
                              [[self.id]:[self.id, "9999"]]:
            if row.value['type'] == 'Ping':
                yield Ping.wrap(row.value)
            if row.value['type'] == 'Comment':
                yield Comment.wrap(row.value)

    def update_from_entry(self, entry):
        self.title = stripentities(entry['title'])
        self.author = app.ctxt.request.environ.get('REMOTE_USER')
        if 'summary' in entry:
            self.summary = entry['summary']
        body = HTML(entry['content'][0].value) | HTMLSanitizer() | \
               Transformer(".[local-name()='div']").unwrap()
        self.body = body.render('xhtml', encoding=None).strip()
        self.tags = [tag.term for tag in entry.get('tags', [])]

    def _extract_summary(self):
        if not self.body:
            return ''
        body = HTML('<div>' + self.body + '</div>')
        return body.select("p[1]//text()").render('text', encoding=None)

    def _make_slug(self, sep=u'-'):
        title = unicodedata.normalize('NFKD', self.title)
        slug = title.encode('ascii', 'ignore')
        slug = re.sub('[^\w\s-]', '', slug).strip().lower()
        return re.sub('[-\s]+', sep, slug)


class Ping(Document):
    type = TextField()
    post_id = TextField()
    uri = TextField()
    title = TextField()
    excerpt = TextField(default='')
    author = TextField()
    time = DateTimeField()
    published = BooleanField(default=False)

    def store(self, db):
        self.type = 'Ping'
        if not self.time:
            self.time = datetime.now()
        Document.store(self, db)


class Comment(Document):
    type = TextField()
    post_id = TextField()
    openid = TextField()
    author = TextField()
    content = TextField(default='')
    markup = TextField(default='')
    time = DateTimeField()
    openid_server = TextField()
    openid_identity = TextField()
    authenticated = BooleanField(default=False)
    published = BooleanField(default=False)

    def store(self, db):
        self.type = 'Comment'
        if not self.time:
            self.time = datetime.now()
        Document.store(self, db)
