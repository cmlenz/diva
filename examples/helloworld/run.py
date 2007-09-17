import logging
import os
from wsgiref.simple_server import make_server

from webapp.core import Application
from webapp.routing import path_to
from webapp.templating import output, render
from webapp.ui import add_stylesheet

@output('index.html')
def index(request, response):
    add_stylesheet(path_to.media('layout.css'))
    return render(message='Hello, world!')

if __name__ == '__main__':
    logging.basicConfig(level=logging.DEBUG)

    app = Application({'debug': 'true'},
        static_dir=os.path.join(os.path.dirname(__file__), 'static'),
        templates_dir=os.path.join(os.path.dirname(__file__), 'templates')
    )
    app.routing.add('/', index)

    server = make_server('', 8080, app)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
