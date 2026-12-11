import pytest

from coordinator.cases import SHOWCASE, evaluation_suite, showcase_case


@pytest.fixture(params=list(SHOWCASE))
def showcase(request):
    return showcase_case(request.param)


@pytest.fixture(scope="session")
def suite():
    return evaluation_suite()
