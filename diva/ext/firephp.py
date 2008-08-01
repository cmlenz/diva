# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Logging handler that sends log messages to Firefix over the Firebug and
FirePHP extensions. See <http://www.firephp.org/> for more information.
"""

from time import time
import logging
import re

from diva import app
from diva.debugging import _extract_traceback
from simplejson import dumps

__all__ = ['FirePHPHandler']
__docformat__ = 'restructuredtext en'


class FirePHPHandler(logging.Handler):

    LEVEL_MAP = {'DEBUG': 'LOG', 'WARNING': 'WARN', 'CRITICAL': 'ERROR'}
    PREFIX = 'X-FirePHP-Data-'
    USER_AGENT_RE = re.compile(r'\sFirePHP\/([\.|\d]*)\s?')

    def emit(self, record):
        request = getattr(app.ctxt, 'request', None)
        if not request or not self.USER_AGENT_RE.search(request.user_agent):
            return
        response = app.ctxt.response

        prefix = self.PREFIX
        counter = request.environ.get('diva.firephp_counter', 2)

        if counter <= 2:
            response.headers[prefix + '100000000001'] = '{'
            response.headers[prefix + '300000000001'] = '"FirePHP.Firebug.Console":['
            response.headers[prefix + '399999999999'] = '["__SKIP__"]],'
            response.headers[prefix + '999999999999'] = '"__SKIP__":"__SKIP__"}'
        secs = str(int(time()))[-3:]

        msgid = '3' + secs + ('%08d' % counter)
        if record.exc_info:
            exc_type, exc_value, exc_tb = record.exc_info
            frames = _extract_traceback(exc_tb)
            response.headers[prefix + msgid] = dumps([
                'EXCEPTION', {
                    'Type': 'throw',
                    'Class': exc_type.__name__,
                    'Message': record.getMessage(),
                    'File': frames[-1]['filename'],
                    'Line': frames[-1]['lineno'],
                    'Function': frames[-1]['name'],
                    'Trace': list(reversed([{
                        'function': frame['name'],
                        'line': frame['lineno'],
                        'file': frame['filename'],
                        'args': [
                            self._obj_to_json(arg) for arg in [
                                frame['locals'][argname] for argname in frame['args']
                            ]
                        ]
                    } for frame in frames]))
                }
            ]) + ','
        else:
            msgtype = self.LEVEL_MAP.get(record.levelname, record.levelname)
            msgid = '3' + secs + ('%08d' % counter)
            response.headers[prefix + msgid] = dumps(
                [msgtype, record.getMessage()]
            ) + ','

        counter += 1
        request.environ['diva.firephp_counter'] = counter

    def _obj_to_json(self, obj):
        if isinstance(obj, (dict, list, tuple, basestring, int, long, float)):
            return obj
        return repr(obj)
