import os

from diva.chrome import add_stylesheet
from diva.core import Application
from diva.routing import path_to, Routing
from diva.templating import output, render

@output('index.html')
def index(request, response):
    add_stylesheet(path_to.media('layout.css'))
    return render(message='Hello, world!')

if __name__ == '__main__':
    from diva.server import main

    basedir = os.path.dirname(__file__)
    main(Application(
        template_dirs = [os.path.join(basedir, 'templates')],
        debug = True,
        routing = Routing() \
            .add('/', index) \
            .add('/media/{filename:.+}', 'diva.static:directory', name='media',
                 defaults={'path': os.path.join(basedir, 'static')})
    ))
