import logging
import os
from wsgiref.simple_server import make_server

from couchdb import Database
from webapp.core import Application


class Geddit(Application):

    def couchdb(self):
        uri = self.config.get('couchdb_uri')
        return Database(uri)
    couchdb = property(couchdb)


if __name__ == '__main__':
    logging.basicConfig(level=logging.DEBUG)

    app = Geddit({
            'couchdb_uri': 'http://localhost:8888/geddit/',
            'debug': 'true'
        },
        package = 'geddit',
        static_dir = os.path.join(os.path.dirname(__file__), 'static'),
        templates_dir = os.path.join(os.path.dirname(__file__), 'templates')
    )

    server = make_server('', 8080, app)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
