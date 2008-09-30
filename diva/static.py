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
import stat

from diva import app
from diva.http import abort, allow, match
from diva.util import relpath

__all__ = ['directory', 'file']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.static')


@allow('GET')
def directory(request, response, path, filename):
    """Serve static files from a given directory.
    
    :param request: the HTTP request object
    :param response: the HTTP response object
    :param path: the path to the directory
    :param filename: relative path to a given file in the directory
    """
    filepath = os.path.join(path, filename)
    if not os.path.normpath(filepath).startswith(os.path.normpath(path)):
        abort(403)
    return file(request, response, filepath)


@allow('GET')
def file(request, response, path):
    """Serve a static files from a given path.
    
    :param request: the HTTP request object
    :param response: the HTTP response object
    :param path: the path to the file
    """
    filepath = os.path.normpath(path)
    try:
        st = os.stat(filepath)
    except (IOError, OSError):
        abort(404)
    if not stat.S_ISREG(st.st_mode): # not a file
        abort(404)
    match(last_modified=st.st_mtime)

    log.debug('Serving static file from %r', relpath(filepath))
    mimetype, encoding = app.mime_types.guess_type(filepath)
    if encoding:
        encoding = 'charset=%s' % encoding
    response.content_type = ';'.join(filter(None, [
        mimetype or 'application/octet-stream',
        encoding
    ]))
    response.content_length = st.st_size

    fileobj = open(filepath, 'rb')
    wrapper = request.environ.get('wsgi.file_wrapper', FileIter)
    return wrapper(fileobj, 4096)


class FileIter(object):
    """Wrapper for iteration over file-like objects that provides configurable
    chunking and a `close()` method to close the underlying file descriptor.
    """

    def __init__(self, fileobj, chunk_size):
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
