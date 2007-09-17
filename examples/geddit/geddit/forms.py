from webapp.forms import Form, TextValidator


class LinkForm(Form):
    username = TextValidator(required=True)
    url = TextValidator(required=True)
    title = TextValidator(required=True)


class CommentForm(Form):
    username = TextValidator(required=True)
    content = TextValidator(required=True)
