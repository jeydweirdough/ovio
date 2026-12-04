"""Temporary synthetic databases only. Never uses the staged official Neon URL."""
from datetime import datetime, timezone
import json
import struct
from types import SimpleNamespace
import pytest
from sqlalchemy import select
from modules.finance.data.postgres_driver import connection_options, channel_bound_connection


def test_tls_and_url_options_fail_closed_without_echoing_secrets():
    url,binding,options=connection_options('postgresql://test:p%40ss@localhost/test?sslmode=require&channel_binding=require')
    assert options['password']=='p@ss' and binding=='require'
    assert options['ssl_context'].check_hostname and options['ssl_context'].verify_mode==2
    for query in ('sslmode=disable','channel_binding=disable','connect_timeout=0','connect_timeout=100','options=private-token','sslmode=require&sslmode=disable'):
        with pytest.raises(ValueError) as failure:connection_options('postgresql://test:secret@localhost/test?'+query)
        assert 'private-token' not in str(failure.value) and 'postgresql://' not in str(failure.value)


def test_required_channel_binding_rejects_plain_authentication(monkeypatch):
    from pg8000.dbapi import InterfaceError,Connection
    secured=channel_bound_connection(True)
    instance=secured.__new__(secured);instance._finance_scram_plus=False
    for data in (struct.pack('!i',0),struct.pack('!i',3),struct.pack('!i',10)+b'SCRAM-SHA-256\0\0'):
        with pytest.raises(InterfaceError):instance.handle_AUTHENTICATION_REQUEST(data,{})
    def pretend_plain(self,data,context):self.auth=SimpleNamespace(mechanism_name='SCRAM-SHA-256')
    monkeypatch.setattr(Connection,'handle_AUTHENTICATION_REQUEST',pretend_plain)
    with pytest.raises(InterfaceError):instance.handle_AUTHENTICATION_REQUEST(struct.pack('!i',10)+b'SCRAM-SHA-256-PLUS\0\0',{})


def test_upgrade_from_0022_preserves_all_existing_columns_and_rows(tmp_path):
    from alembic import command
    from modules.finance.data.db import make_engine
    from modules.finance.data.migrate import _config
    from sqlalchemy import MetaData, Table
    engine=make_engine('sqlite:///'+(tmp_path/'old-finance.db').as_posix())
    command.upgrade(_config(engine),'0022')
    before_meta=MetaData();before_meta.reflect(engine)
    with engine.begin() as db:
        db.execute(before_meta.tables['nbfi_suppliers'].insert().values(id='supplier',name='Synthetic supplier',
            vat_registered=False,terms_days=30,is_active=True,created_by='Synthetic operator',created_at=datetime.now(timezone.utc)))
    def snapshot():
        with engine.connect() as db:
            return {name: sorted([repr(tuple(r)) for r in db.execute(select(*table.c))])
                for name,table in before_meta.tables.items() if name!='nbfi_alembic_version'}
    before=snapshot()
    command.upgrade(_config(engine),'head')
    assert snapshot()==before
    with engine.connect() as db:
        supplier=db.execute(__import__('sqlalchemy').text('SELECT tax_defaults_confirmed,import_details FROM nbfi_suppliers')).one()
        assert supplier[0]==0 and json.loads(supplier[1])=={}
    engine.dispose()
