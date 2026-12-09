FROM public.ecr.aws/lambda/python:3.12

# Runtime dependencies come from the hash-locked requirements.txt (compiled from pyproject.toml,
# command in its header), wheels only. A wheel whose bytes differ from the lock, including the
# still-client and axxess-suite release wheels, fails the build.
COPY requirements.txt ${LAMBDA_TASK_ROOT}/requirements.txt
RUN pip install --no-cache-dir --require-hashes --only-binary :all: \
        -r ${LAMBDA_TASK_ROOT}/requirements.txt -t ${LAMBDA_TASK_ROOT}

# The package itself is plain source: copied, not built, so no unpinned build tools are fetched.
COPY src/omnidamus/ ${LAMBDA_TASK_ROOT}/omnidamus/
COPY lambda_handler.py ${LAMBDA_TASK_ROOT}/

CMD ["lambda_handler.handler"]
