from webapp.database import db
from webapp.routing import path_to, redirect_to
from webapp.templating import output, render

@output('index.html')
def index(request, response):
    return render()
