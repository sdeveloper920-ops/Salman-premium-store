from app import app, db, Category
with app.app_context():
    if Category.query.count()==0:
        db.session.add_all([
            Category(name='Content & Design', icon='🎨'),
            Category(name='Digital Marketing', icon='📣'),
            Category(name='Website Services', icon='🌐'),
            Category(name='Social Media Management', icon='📱'),
        ])
        db.session.commit()
        print('Starter categories added. Add only services you are authorized to provide.')
    else: print('Categories already exist.')
