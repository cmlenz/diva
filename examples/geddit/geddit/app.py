#!/usr/bin/env python

import os

from couchdb import Database
from diva.core import Application


class Geddit(Application):
    package = 'geddit'

    def __init__(self, db_uri=None, **kwargs):
        basedir = os.path.dirname(__file__)
        Application.__init__(self,
            routing=os.path.join(basedir, 'routing.cfg'),
            templates_dir=os.path.join(basedir, 'templates'),
            locale_dir=os.path.join(basedir, 'locale'),
            **kwargs
        )
        self.config['db_uri'] = db_uri

    def db(self):
        if not hasattr(self.ctxt, 'db'):
            self.ctxt.db = Database(self.config.get('db_uri'))
        return self.ctxt.db
    db = property(db)


if __name__ == '__main__':
    from diva.server import main
    main(Geddit(db_uri='http://localhost:5984/geddit/', debug=True))
