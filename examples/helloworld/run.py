import os

from webapp.core import Application
from webapp.routing import path_to
from webapp.templating import output, render
from webapp.ui import add_stylesheet

@output('index.html')
def index(request, response):
    add_stylesheet(path_to.media('layout.css'))
    return render(message='Hello, world!')

if __name__ == '__main__':
    from webapp.server import serve
    app = Application(
        static_dir=os.path.join(os.path.dirname(__file__), 'static'),
        templates_dir=os.path.join(os.path.dirname(__file__), 'templates'),
        debug = 'true'
    )
    app.routing.add('/', index)
    serve(app)
