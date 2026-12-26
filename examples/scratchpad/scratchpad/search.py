# -*- coding: utf-8 -*-

import logging
from datetime import datetime
from operator import itemgetter
from random import random

from diva.util import hex_digest
from pygments.lexers import get_lexer_for_mimetype
from whoosh import fields, query
from whoosh.qparser import QueryParser, MultifieldParser

log = logging.getLogger('scratchpad.search')

schema = fields.Schema(
    uid = fields.ID(stored=True),
    rev = fields.STORED,
    author = fields.KEYWORD(stored=True),
    language = fields.KEYWORD(stored=True),
    time = fields.DATETIME(stored=True),
    title = fields.TEXT(stored=True),
    content = fields.TEXT(stored=True),
    description = fields.TEXT(stored=True)
)


def add_snippet(idx, title=None, author=None, type=None, time=None,
                content=None, description=None):
    lexer = None
    if type:
        lexer = get_lexer_for_mimetype(type)
    searcher = idx.searcher()
    while True:
        uid = hex_digest(random())[:6]
        if not searcher.search(query.Term('uid', uid)):
            break

    writer = idx.writer()
    writer.add_document(uid=unicode(uid),
                        title=unicode(title),
                        author=unicode(author),
                        language=lexer and u' '.join(lexer.aliases) or '',
                        time=time or datetime.utcnow(),
                        content=unicode(content),
                        description=unicode(description),
                        rev=1)
    writer.commit()

    return uid


def get_snippet(idx, uid):
    searcher = idx.searcher()
    results = searcher.search(query.Term('uid', uid), sortedby='time',
                              reverse=True)
    if results:
        return results[0]


def list_index(idx, author=None, language=None, limit=15):
    q = u'*'
    if author is not None:
        q = u'author:(%s)' % (author,)
    elif language is not None:
        q = u'language:(%s)' % (language,)
    log.debug('Doing list index query %r with limit %d', q, limit)
    searcher = idx.searcher()
    parser = QueryParser('content', schema=schema)
    results = searcher.search(parser.parse(q), sortedby='time', reverse=True,
                              limit=limit)
    log.debug('Searcher returned %r', results)
    return results


def search_index(idx, q, limit=15):
    searcher = idx.searcher()
    parser = MultifieldParser(['title', 'content', 'description'],
                              schema=schema)
    results = searcher.search(parser.parse(q), limit=limit)
    log.debug('Searcher returned %r', results)
    return results
