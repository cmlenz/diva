#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os

from diva.core import Application
from diva.routing import Routing
from diva.templating import output, render


@output('index.html')
def index(request, response):
    return render(message='Hello, world!')


if __name__ == '__main__':
    from diva.server import main

    basedir = os.path.dirname(__file__)
    main(Application(
        template_dirs = [os.path.join(basedir, 'templates')],
        csrf_protection = False,
        debug = True,
        routing = Routing() \
            .add('/', index) \
            .add('/media/{filename:.+}', 'diva.static:directory', name='media',
                 defaults={'path': os.path.join(basedir, 'static')})
    ))
