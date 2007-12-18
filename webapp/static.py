# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

"""Static file serving."""

import logging
import os

from webapp import app
from webapp.http import abort, match
from webapp.utils import relpath

log = logging.getLogger('webapp.static')

def file(request, response, path):
    for dirname in app.static_dirs:
        filepath = os.path.join(dirname, path)
        if not os.path.isfile(filepath):
            continue
        if not os.path.normpath(filepath).startswith(os.path.normpath(dirname)):
            abort(403)
        match(last_modified=os.path.getmtime(filepath))
        log.debug('Serving static file from %r', relpath(filepath))
        mimetype, encoding = app.mime_types.guess_type(filepath)
        if encoding:
            encoding = 'charset=%s' % encoding
        response.headers['Content-Type'] = ';'.join(filter(None, [
            mimetype or 'application/octet-stream',
            encoding
        ]))
        fileobj = open(filepath, 'rb')
        if 'wsgi.file_wrapper' in request.environ:
            return request.environ['wsgi.file_wrapper'](fileobj, 4096)
        else:
            return iter(lambda: fileobj.read(4096), '')
    abort(404)
