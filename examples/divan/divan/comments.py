# -*- coding: utf-8 -*-

from cgi import parse_header
from datetime import datetime
from hashlib import md5
import logging
from urllib import urlencode
from urlparse import urlsplit, urlunsplit

from diva import app, session
from diva.forms import Form, TextValidator
from diva.http import abort
from diva.routing import abs_url, path_to, redirect_to
from diva.templating import output, render
from genshi import escape, HTML, ParseError
from genshi.filters import HTMLSanitizer
from openid.consumer.consumer import Consumer, CANCEL, FAILURE, SUCCESS
from openid.consumer.discover import DiscoveryFailure
from openid.extensions.sreg import SRegRequest, SRegResponse
from openid import oidutil

from divan import moderation, view
from divan.model import Post, Comment

log = logging.getLogger('divan.comments')
openid_log = logging.getLogger('openid.consumer')
oidutil.log = lambda msg, lvl=0: openid_log.debug(msg)


def to_xhtml(text):
    if text is None:
        text = ''
    try:
        from markdown2 import markdown
    except ImportError:
        log.warning('markdown2 import failed', exc_info=True)
        return HTML(escape(text))
    else:
        return HTML(markdown(text, html4tags=True)) | HTMLSanitizer()


class CommentForm(Form):
    openid_url = TextValidator()
    author = TextValidator()
    email = TextValidator()
    content = TextValidator(required=True)


@output('comment.html')
def authenticate(request, response, id):
    comment = Comment.load(app.db, id) or abort(404)
    post = Post.load(app.db, comment.post_id) or abort(404)
    if not post.allow_comments:
        abort(403)
    mode = request.GET['openid.mode']

    consumer = Consumer(app.ctxt.session, None)
    auth_resp = consumer.complete(request.GET, request.url)

    if auth_resp.status == CANCEL:
        del app.db[comment.id]

    if auth_resp.status == FAILURE:
        log.warning('Validation of OpenID authentication for %r failed: %r',
                    comment.openid, auth_resp.message)

    elif auth_resp.status == SUCCESS:
        log.info('OpenID authentication for %r validated by %r',
                 comment.openid, comment.openid_server)
        comment.authenticated = True

        sreg_req = SRegResponse.fromSuccessResponse(auth_resp)
        if sreg_req and sreg_req.data:
            if not comment.email:
                comment.email = sreg_req.data.get('email')
            if not comment.author:
                comment.author = sreg_req.data.get('fullname')

        session.set('openid', comment.openid)
        session.set('author', comment.author)
        session.set('email', comment.email)

        if Comment.is_whitelisted(comment.openid):
            # OpenID of commenter is on the whitelist, no moderation needed
            comment.published = True
            post.num_comments += 1
            app.db.update([comment, post])
            log.info('Published comment by %r <%s>', comment.author,
                     comment.openid)
            redirect_to('post', *post.path())

        comment.store(app.db)
        moderation.notify(post, comment)
        log.info('Comment by %r <%s> awaiting moderation', comment.author,
                 comment.openid)
        return render('thanks.html', post=post, comment=comment)

    redirect_to('post', *post.path())


@output('comment.html')
def comment(request, response, refid):
    post = Post.load(app.db, refid) or abort(404)
    if not post.allow_comments:
        abort(403)
    form = CommentForm()
    preview = None

    if request.method == 'POST':
        if 'cancel' in request.POST:
            return redirect_to(view.post, *post.path())
        if form.validate(request.POST) and 'preview' not in request.POST:
            try:
                markup = to_xhtml(form['content']).render('xhtml',
                                                          encoding=None)
            except ParseError, e:
                form.errors['content'] = ['HTML parsing error: %s' % e]
            else:
                comment = Comment(
                    post_id = post.id,
                    time = datetime.utcnow(),
                    markup = markup,
                    **form.data
                )
                if not form['openid_url']:
                    comment.store(app.db)
                    moderation.notify(post, comment)
                    log.info('Comment by %r <%s> awaiting moderation',
                             comment.author, comment.openid)
                    return render('thanks.html', post=post, comment=comment)

                log.info('Attempting OpenID authentication for %r',
                         form['openid_url'])
                consumer = Consumer(app.ctxt.session, None)
                try:
                    auth_req = consumer.begin(form['openid_url'])
                    if not form['author'] or not form['email']:
                        auth_req.addExtension(SRegRequest(required=[
                            'fullname',
                            'email'
                        ]))
                except DiscoveryFailure, e:
                    form.errors['openid_url'] = [e.args[0]]
                else:
                    comment.openid = auth_req.endpoint.claimed_id
                    comment.openid_server = auth_req.endpoint.server_url
                    comment.openid_identity = auth_req.endpoint.local_id
                    comment.store(app.db)

                    return redirect_to(auth_req.redirectURL(
                        realm = abs_url(path_to('index')),
                        return_to = abs_url(path_to('authenticate', comment.id))
                    ))

        try:
            preview = to_xhtml(form['content'])
        except ParseError, e:
            form.errors['content'] = ['HTML parsing error: %s' % e]

    else:
        form['openid'] = session.get('openid')
        form['author'] = session.get('author')
        form['email'] = session.get('email')

    return render(
        errors = form.errors,
        form = form,
        gravatar_hash = lambda email: md5(email.strip().lower()).hexdigest(),
        post = post,
        preview = preview
    )
