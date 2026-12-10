import hmac
import os
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, render_template, request, redirect, url_for,
                   flash, session, abort)
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Email

from database import db, Pergunta, Post

# Carrega as variáveis do arquivo .env (usado só no computador local)
load_dotenv()

app = Flask(__name__)

# CONFIGURAÇÕES (nenhum segredo fica escrito no código)
app.config['SECRET_KEY'] = os.environ['SECRET_KEY']
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ['DATABASE_URL']
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 280,
}
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

ADMIN_PASSWORD = os.environ['ADMIN_PASSWORD']

# INICIALIZA BANCO E PROTEÇÃO CSRF
db.init_app(app)
CSRFProtect(app)


# LOGIN DO ADMIN

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('admin'):
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        senha = request.form.get('senha', '')
        if hmac.compare_digest(senha.encode(), ADMIN_PASSWORD.encode()):
            session.clear()
            session['admin'] = True
            return redirect(url_for('admin'))
        flash('Senha incorreta.', 'danger')
    return render_template('login.html')


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('index'))


# FORMULÁRIOS

class PerguntaForm(FlaskForm):
    nome = StringField('Nome', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    titulo = StringField('Título da Pergunta', validators=[DataRequired()])
    pergunta = TextAreaField('Sua Pergunta', validators=[DataRequired()])
    enviar = SubmitField('Enviar Pergunta')


class PostForm(FlaskForm):
    titulo = StringField('Título do Post', validators=[DataRequired()])
    conteudo = TextAreaField('Conteúdo', validators=[DataRequired()])
    autor = StringField('Autor', validators=[DataRequired()])
    enviar = SubmitField('Publicar Post')


class RespostaForm(FlaskForm):
    resposta = TextAreaField('Resposta', validators=[DataRequired()])
    enviar = SubmitField('Enviar Resposta')


# ROTAS PÚBLICAS

@app.route('/')
def index():
    posts = Post.query.order_by(Post.data_criacao.desc()).all()
    return render_template('index.html', posts=posts)


@app.route('/perguntas', methods=['GET', 'POST'])
def perguntas():
    form = PerguntaForm()
    if form.validate_on_submit():
        nova_pergunta = Pergunta(
            nome=form.nome.data,
            email=form.email.data,
            titulo=form.titulo.data,
            pergunta=form.pergunta.data
        )
        db.session.add(nova_pergunta)
        db.session.commit()
        flash('Pergunta enviada com sucesso!', 'success')
        return redirect(url_for('perguntas'))
    return render_template('perguntas.html', form=form)


# ROTAS DO ADMIN (exigem login)

@app.route('/admin')
@login_required
def admin():
    perguntas = Pergunta.query.order_by(Pergunta.data_criacao.desc()).all()
    posts = Post.query.order_by(Post.data_criacao.desc()).all()
    return render_template('admin.html', perguntas=perguntas, posts=posts)


@app.route('/responder/<int:pergunta_id>', methods=['GET', 'POST'])
@login_required
def responder_pergunta(pergunta_id):
    pergunta = db.get_or_404(Pergunta, pergunta_id)
    form = RespostaForm()

    if form.validate_on_submit():
        pergunta.resposta = form.resposta.data
        pergunta.respondida = True
        db.session.commit()
        flash('Resposta enviada com sucesso!', 'success')
        return redirect(url_for('admin'))

    return render_template('responder.html', pergunta=pergunta, form=form)


@app.route('/novo-post', methods=['GET', 'POST'])
@login_required
def novo_post():
    form = PostForm()
    if form.validate_on_submit():
        novo_post = Post(
            titulo=form.titulo.data,
            conteudo=form.conteudo.data,
            autor=form.autor.data
        )
        db.session.add(novo_post)
        db.session.commit()
        flash('Post publicado com sucesso!', 'success')
        return redirect(url_for('admin'))

    return render_template('novo_post.html', form=form)


# Exclusões agora são POST (protegidas por CSRF), não links GET
@app.route('/deletar-pergunta/<int:pergunta_id>', methods=['POST'])
@login_required
def deletar_pergunta(pergunta_id):
    pergunta = db.get_or_404(Pergunta, pergunta_id)
    db.session.delete(pergunta)
    db.session.commit()
    flash('Pergunta deletada com sucesso!', 'success')
    return redirect(url_for('admin'))


@app.route('/deletar-post/<int:post_id>', methods=['POST'])
@login_required
def deletar_post(post_id):
    post = db.get_or_404(Post, post_id)
    db.session.delete(post)
    db.session.commit()
    flash('Post deletado com sucesso!', 'success')
    return redirect(url_for('admin'))


# EXECUÇÃO

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
