# -*- coding: utf-8 -*-

from datetime import datetime
from itertools import groupby

from couchdb.mapping import Document, Mapping, BooleanField, DateTimeField, \
                            IntegerField, TextField, DictField, ListField, \
                            ViewField
from diva import app
from genshi.core import Stream, START, END
from genshi.input import HTML
from genshi.path import Path


class Post(Document):
    type = TextField(default='Post')
    slug = TextField()
    title = TextField()
    author = TextField(default='anonymous')
    summary = TextField(default='')
    body = TextField(default='')
    extended = TextField(default='')
    published = DateTimeField()
    updated = DateTimeField()
    draft = BooleanField()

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
        if not self.published:
            self.published = datetime.now()
        if update_timestamp or not self.updated:
            self.updated = datetime.now()
        Document.store(self, db)

    all_months = ViewField('posts', '''
        function(doc) {
          if (doc.type == 'Post' && !doc.draft) {
            var year = parseInt(doc.published.substr(0, 4), 10);
            var month = parseInt(doc.published.substr(5, 2), 10);
            emit([year, month], 1);
          }
        }''', '''
        function(keys, values) {
          return sum(values);
        }''',
        wrapper=lambda row: datetime(row['key'][0], row['key'][1], 1),
        name='months', group=True)

    all_tags = ViewField('posts', '''
        function(doc) {
          if (doc.type == 'Post' && !doc.draft && doc.tags) {
            for (var idx in doc.tags) {
              emit(doc.tags[idx], 1);
            }
          }
        }''', '''
        function(keys, values) {
          return sum(values);
        }''',
        wrapper=lambda row: row['key'],
        name='tags', group=True)

    by_month = ViewField('posts', '''
        function(doc) {
          if (doc.type == 'Post' && !doc.draft) {
            var year = parseInt(doc.published.substr(0, 4), 10);
            var month = parseInt(doc.published.substr(5, 2), 10);
            emit([year, month, doc.published], {
              slug: doc.slug, title: doc.title, author: doc.author,
              summary: doc.summary, published: doc.published,
              updated: doc.updated, tags: doc.tags
            });
          }
        }''')

    by_slug = ViewField('posts', '''
        function(doc) {
          if (doc.type == 'Post' && !doc.draft) {
            var year = parseInt(doc.published.substr(0, 4), 10);
            var month = parseInt(doc.published.substr(5, 2), 10);
            emit([year, month, doc.slug], doc);
          }
        }''')

    by_tag = ViewField('posts', u'''
        function(doc) {
          if (doc.type == 'Post' && !doc.draft && doc.tags) {
            for (var idx in doc.tags) {
              emit([doc.tags[idx], doc.published], {
                slug: doc.slug, title: doc.title, author: doc.author,
                published: doc.published, updated: doc.updated,
                summary: doc.summary, body: doc.body, tags: doc.tags,
                extended: doc.extended != '' ? '…' : null
              });
            }
          }
        }''')

    by_time = ViewField('posts', u'''
        function(doc) {
          if (doc.type == 'Post' && !doc.draft) {
            emit([doc.published], {
              slug: doc.slug, title: doc.title, author: doc.author,
              summary: doc.summary, body: doc.body, published: doc.published,
              updated: doc.updated, extended: doc.extended != '' ? '…' : null,
              tags: doc.tags, allow_comments: doc.allow_comments,
              num_comments: doc.num_comments, allow_pings: doc.allow_pings,
              num_pings: doc.num_pings});
          }
        }''')

    by_update = ViewField('posts', '''
        function(doc) {
          if (doc.type == 'Post') {
            emit([doc.updated], null);
          }
        }''')

    def get_reactions(self):
        for reaction in Reaction.by_post(app.db)[[self.id]:[self.id, "9999"]]:
            if reaction['type'] == 'Ping':
                yield Ping.wrap(reaction._data)
            if reaction['type'] == 'Comment':
                yield Comment.wrap(reaction._data)


class Reaction(Document):
    post_id = TextField()

    by_post = ViewField('reactions', '''
        function(doc) {
          if (doc.type == 'Ping' && doc.published) {
            emit([doc.post_id, doc.time], {
              type: doc.type, uri: doc.uri, title: doc.title,
              author: doc.author, excerpt: doc.excerpt,
              time: doc.time
            });
          } else if (doc.type == 'Comment' && doc.published) {
            emit([doc.post_id, doc.time], {
              type: doc.type, openid: doc.openid, author: doc.author,
              email: doc.email, markup: doc.markup, time: doc.time
            });
          }
        }''')

    by_time = ViewField('reactions', '''
        function(doc) {
          if (doc.type == 'Ping' && !doc.published) {
            emit([doc.time, doc.type], doc);
          } else if (doc.type == 'Comment' && !doc.published &&
                     (!doc.openid || doc.authenticated)) {
            emit([doc.time, doc.type], doc);
          }
        }''')

    @property
    def is_author(self):
        return False


class Ping(Reaction):
    type = TextField(default='Ping')
    uri = TextField()
    title = TextField()
    excerpt = TextField(default='')
    author = TextField()
    time = DateTimeField()
    published = BooleanField(default=False)

    by_uri = ViewField('pings', '''
        function(doc) {
          if (doc.type == 'Ping') {
            emit([doc.post_id, doc.uri], null);
          }
        }''')

    @property
    def is_author(self):
        uri = app.config.get('blog_uri')
        if uri:
            return self.uri.startswith(uri)
        return False


class Comment(Reaction):
    type = TextField(default='Comment')
    openid = TextField()
    email = TextField()
    author = TextField()
    content = TextField(default='')
    markup = TextField(default='')
    time = DateTimeField()
    openid_server = TextField()
    openid_identity = TextField()
    authenticated = BooleanField(default=False)
    published = BooleanField(default=False)

    whitelist = ViewField('comments', '''
        function(doc) {
          if (doc.type == 'Comment' && doc.published) {
            emit(doc.openid, 1);
          }
        }''', '''
        function(keys, values) {
          return sum(values);
        }''', wrapper=lambda row: bool(row))

    @classmethod
    def is_whitelisted(cls, openid):
        rows = cls.whitelist(app.db, group=True)[openid]
        return len(rows) > 0

    @property
    def is_author(self):
        openid = app.config.get('blog_author_openid')
        if openid:
            return self.openid == openid
        return False


class PageView(Document):
    type = TextField(default='PageView')
    time = DateTimeField()
    addr = TextField()
    user_agent = TextField()
    url = TextField()
    title = TextField()
    referrer = TextField()
    language = TextField()
    screen = DictField(Mapping.build(
        width = IntegerField(),
        height = IntegerField()
    ))
    window = DictField(Mapping.build(
        width = IntegerField(),
        height = IntegerField()
    ))
    depth = IntegerField()
    cookies = BooleanField()
    tzoffset = IntegerField()

    by_time = ViewField('pageviews', '''
        function(doc) {
          if (doc.type == "PageView") {
            emit([doc.time], {
              url: doc.url,
              title: doc.title,
              referrer: doc.referrer
            });
          }
        }''')
