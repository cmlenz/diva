# -*- coding: utf-8 -*-

import textwrap

from diva import app
from diva.forms import Form, TextValidator
from diva.http import allow
from diva.i18n import ngettext
from diva.mail import send_mail, smtp_configured
from diva.routing import abs_url, path_to, redirect_to
from diva.templating import output, render
from genshi.template.text import NewTextTemplate

from divan.model import Post, Ping, Comment


class ModerationForm(Form):
    id = [TextValidator()]


@allow('GET', 'POST')
@output('moderation/index.html')
def index(request, response):
    form = ModerationForm()
    if request.method == 'POST':
        if form.validate(request.POST):
            for doc_id in form['id']:
                doc = app.db[doc_id]

                if 'publish' in request.POST:
                    post = Post.load(app.db, doc['post_id'])
                    if doc['type'] == "Ping":
                        post.num_pings += 1
                    elif doc['type'] == "Comment":
                        post.num_comments += 1
                    doc['published'] = True
                    app.db.update([post, doc])

                elif 'delete' in request.POST:
                    del app.db[doc_id]

        redirect_to(index)

    def iter_reactions():
        for row in app.db.view('_design/reactions/_view/by_time', descending=True):
            if row.value['type'] == 'Comment':
                yield Comment.wrap(row.value)
            elif row.value['type'] == 'Ping':
                yield Ping.wrap(row.value)

    return render(
        errors = form.errors,
        form = form,
        reactions = list(iter_reactions())
    )


def notify(post, reaction):
    # Send an email to someone who can review and maybe publish the comment
    recipients = filter(None,
        [addr.strip() for addr in
         app.config.get('moderation_email_to', '').split(',')]
    )
    if recipients and smtp_configured():
        template = app.templates.load('moderation/notification.txt',
                                      cls=NewTextTemplate)
        body = template.generate(post=post, reaction=reaction,
                                 abs_url=abs_url, path_to=path_to,
                                 quote=quote).render()
        send_mail(
            subject = '[%s] New feedback received on "%s"' % (
                app.ctxt.request.host,
                post.title
            ),
            body = body,
            recipients = recipients
        )


def quote(text, width=76):
    lines = []
    for line in text.splitlines(False):
        lines += textwrap.wrap(line.strip(), replace_whitespace=False,
                               initial_indent='> ', subsequent_indent='> ')
    return '\n'.join(lines)
