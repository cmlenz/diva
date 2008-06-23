import os

from diva.core import Application
from diva.routing import path_to
from diva.templating import output, render
from diva.ui import add_stylesheet

@output('index.html')
def index(request, response):
    add_stylesheet(path_to.media('layout.css'))
    return render(message='Hello, world!')

if __name__ == '__main__':
    from diva.server import serve

    basedir = os.path.dirname(__file__)
    app = Application(
        templates_dir = os.path.join(basedir, 'templates'),
        debug = 'true'
    )
    app.routing.add('/', index)
    app.routing.add('/media/{filename:.+}', 'diva.static:directory',
                    defaults={'path': os.path.join(basedir, 'static')})
    serve(app)
