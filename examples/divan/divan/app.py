#!/usr/bin/env python
# -*- coding: utf-8 -*-

from couchdb import Database
from diva.core import Application


class Blog(Application):
    package = 'divan'

    def __init__(self, db_uri=None, **kwargs):
        Application.__init__(self, **kwargs)
        self.config['db_uri'] = db_uri

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            self.ctxt.db = Database(self.config.get('db_uri'))
        return self.ctxt.db
    db = property(db)


if __name__ == '__main__':
    from diva.server import main
    main(Blog(
        debug = True,
        doctype = 'html5',
        locale = 'en_GB',
        timezone = 'UTC',

        blog_author = 'Joe',
        blog_author_email = 'joe@example.org',
        blog_title = 'Some Blog',
        db_uri = 'http://localhost:5984/divan/',
    ))
