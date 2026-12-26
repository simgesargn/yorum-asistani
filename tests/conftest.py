import pytest

from yorum_asistani import ornek_veri, veritabani


@pytest.fixture
def bos_db():
    db = veritabani.ac(":memory:")
    yield db
    db.close()


@pytest.fixture
def db(bos_db):
    ornek_veri.yukle(bos_db)
    return bos_db
