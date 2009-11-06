# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Logging handler that sends log messages to Firefox over the Firebug and
FirePHP extensions. See <http://www.firephp.org/> for more information.
"""

try:
    from simplejson import dumps
except ImportError:
    from json import dumps
from StringIO import StringIO
from time import time
import logging
import re

from diva import app
from diva.debugging import _extract_traceback, _filter_traceback

__all__ = ['FirePHPHandler']
__docformat__ = 'restructuredtext en'


class FirePHPHandler(logging.Handler):

    CHUNK_SIZE = 4096
    LEVEL_MAP = {
        'DEBUG': 'LOG',
        'INFO': 'INFO',
        'WARNING': 'WARN',
        'CRITICAL': 'ERROR'
    }
    PREFIX_HEADERS = {
        'X-Wf-Protocol-1': 'http://meta.wildfirehq.org/Protocol/JsonStream/0.2',
        'X-Wf-1-Plugin-1': 'http://meta.firephp.org/Wildfire/Plugin/FirePHP/Library-FirePHPCore/0.3',
        'X-Wf-1-Structure-1': 'http://meta.firephp.org/Wildfire/Structure/FirePHP/FirebugConsole/0.1'
    }
    USER_AGENT_RE = re.compile(r'\sFirePHP\/([\.|\d]*)\s?')

    def emit(self, record):
        request = getattr(app.ctxt, 'request', None)
        if not request or not self.USER_AGENT_RE.search(request.user_agent):
            return
        response = app.ctxt.response

        counter = request.environ.get('diva.firephp_counter', 1)

        if counter < 2:
            for name, value in self.PREFIX_HEADERS.items():
                response.headers[name] = value

        if record.exc_info:
            exc_type, exc_value, exc_tb = record.exc_info
            frames = _filter_traceback(_extract_traceback(exc_tb))
            counter = self._add_message(response, {
                'Type': 'EXCEPTION',
                'File': record.pathname,
                'Line': record.lineno
            }, {
                'Class': exc_type.__name__,
                'Type': 'throw',
                'Message': record.getMessage(),
                'File': frames[-1]['filename'],
                'Line': frames[-1]['lineno'],
                'Function': frames[-1]['name'],
                'Trace': list(reversed([{
                    'function': frame['name'],
                    'line': frame['lineno'],
                    'file': frame['filename'],
                    'args': [self._obj_to_json(frame['locals'][arg])
                             for arg in frame['args']]
                } for frame in frames]))
            }, counter)
        else:
            counter = self._add_message(response, {
                'Type': self.LEVEL_MAP.get(record.levelname, record.levelname),
                'File': record.pathname,
                'Line': record.lineno
            }, record.getMessage(), counter)

        request.environ['diva.firephp_counter'] = counter

    def _add_message(self, response, meta, body, counter,
                     chunk_size=CHUNK_SIZE):
        header = 'X-Wf-1-1-1-%d'
        payload = dumps([meta, body])
        buf = StringIO(payload)
        first = True
        while 1:
            chunk = '|' + buf.read(chunk_size) + '|'
            if first:
                chunk = str(len(payload)) + chunk
                first = False
            last = len(chunk) < chunk_size
            if not last:
                chunk = chunk + '\\'
            response.headers[header % counter] = chunk
            counter += 1
            if last:
                break
        return counter

    def _obj_to_json(self, obj, default=None):
        try:
            dumps(obj)
            return obj
        except TypeError:
            if default is None:
                default = repr(obj)
            return default
