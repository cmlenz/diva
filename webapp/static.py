# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Static file serving."""

import logging
import os

from webapp import app
from webapp.http import abort, match
from webapp.utils import relpath

__all__ = ['directory', 'file']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.static')

def directory(request, response, path, filename=None):
    filepath = os.path.join(path, filename)
    if not os.path.normpath(filepath).startswith(os.path.normpath(path)):
        abort(403)
    return file(request, response, filepath)

def file(request, response, path):
    filepath = os.path.normpath(path)
    if not os.path.isfile(filepath):
        abort(404)
    match(last_modified=os.path.getmtime(filepath))

    log.debug('Serving static file from %r', relpath(filepath))
    mimetype, encoding = app.mime_types.guess_type(filepath)
    if encoding:
        encoding = 'charset=%s' % encoding
    response.content_type = ';'.join(filter(None, [
        mimetype or 'application/octet-stream',
        encoding
    ]))

    fileobj = open(filepath, 'rb')
    wrapper = request.environ.get('wsgi.file_wrapper', FileIter)
    return wrapper(fileobj, 4096)


class FileIter(object):

    def __init__(self, fileobj, chunk_size=4096):
        self.fileobj = fileobj
        self.chunk_size = chunk_size

    def __iter__(self):
        return self

    def close(self):
        self.fileobj.close()

    def next(self):
        chunk = self.fileobj.read(self.chunk_size)
        if not chunk:
            raise StopIteration
        return chunk
