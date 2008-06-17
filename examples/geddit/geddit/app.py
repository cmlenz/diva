#!/usr/bin/env python

import os

from couchdb import Database
from webapp.core import Application


class Geddit(Application):
    package = 'geddit'

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            self.ctxt.db = Database(self.config.get('couchdb_uri'))
        return self.ctxt.db
    db = property(db)


if __name__ == '__main__':
    from webapp.server import serve
    serve(Geddit(
        couchdb_uri = 'http://localhost:5984/geddit/',
        locales_dir = os.path.join(os.path.dirname(__file__), 'locale'),
        debug = 'true'
    ))
