from setuptools import setup, find_packages

setup(
    name="documind",
    version="0.1",
    packages=find_packages(),
    install_requires=["flask", "coloredlogs", "google-cloud-aiplatform", "dotenv","weaviate-client","google-generativeai","requests","pathlib","tree-sitter","tree-sitter-python","tree-sitter-javascript","tree-sitter-typescript","tree-sitter-java","tree-sitter-go","tree-sitter-c","tree-sitter-cpp","tree-sitter-rust","tree-sitter-ruby","tree-sitter-php","tree-sitter-swift","langchain-core","sentence-transformers","psycopg2-binary","flask-sqlalchemy", "unidiff"],
    python_requires=">=3.9",
)