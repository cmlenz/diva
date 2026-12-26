#!/usr/bin/env python
# -*- coding: utf-8 -*-

from couchdb import Database
from couchdb.design import ViewDefinition
from diva.core import Application

from divan.model import Post, Reaction, Ping, Comment, PageView


class Blog(Application):
    package = 'divan'

    def __init__(self, db_uri=None, **kwargs):
        Application.__init__(self, **kwargs)
        self.config['db_uri'] = db_uri

        ViewDefinition.sync_many(self.db, [
            Post.by_month, Post.by_slug, Post.by_tag, Post.by_time,
            Post.by_update, Post.all_months, Post.all_tags,

            Reaction.by_post, Reaction.by_time,
            Comment.whitelist,
            Ping.by_uri,

            PageView.by_time
        ])

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            db_uri = self.config.get('db_uri')
            assert db_uri, 'required configuration option "db_uri" not set'
            self.ctxt.db = Database(db_uri)
        return self.ctxt.db
    db = property(db)


if __name__ == '__main__':
    from diva.server import main
    main(Blog(
        debug = True,
        doctype = 'html5',
        locale = 'en_GB',
        timezone = 'UTC',
        session_secret = 'verysecret',

        blog_author = 'Joe',
        blog_author_email = 'joe@example.org',
        blog_title = 'Some Blog',
        cache_max_age = 60, # seconds
        db_uri = 'http://localhost:5984/divan/',

        flattr_api = 'http://api.flattr.com/js/0.6/load.js?mode=auto',
    ))
