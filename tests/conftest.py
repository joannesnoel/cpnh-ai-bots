import pytest


@pytest.fixture
def sample_text() -> str:
    return (
        "This study examines the effects of climate change on biodiversity. "
        "We collected data from 50 sites across three continents over a period of 10 years. "
        "Our findings indicate a significant decline in species richness in tropical regions."
    )
