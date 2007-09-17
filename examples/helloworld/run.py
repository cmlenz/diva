import logging
import os
from wsgiref.simple_server import make_server

from webapp.core import Application
from webapp.templating import output, render

@output('index.html')
def index(request, response):
    return render(message='Hello, world!')

if __name__ == '__main__':
    logging.basicConfig(level=logging.DEBUG)

    app = Application({'debug': 'true'},
        templates_dir=os.path.join(os.path.dirname(__file__), 'templates')
    )
    app.routing.add('/', index)

    server = make_server('', 8080, app)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
