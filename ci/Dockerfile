FROM jenkins/jenkins:lts-jdk21@sha256:161ec15b027ea80911256552191034bf2aaede1aa39dd06ca1fef60d9b585be5
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ansible-core maven openssh-client curl \
    && rm -rf /var/lib/apt/lists/*
RUN --mount=type=bind,source=.,target=/tmp/ci \
    mkdir -p /usr/share/jenkins/ref/plugins && while read -r name version digest; do \
        file="/tmp/ci/.plugins/$name.jpi"; echo "$digest  $file" | sha256sum -c - && \
        install -m 644 "$file" "/usr/share/jenkins/ref/plugins/$name.jpi" || exit 1; \
    done < /tmp/ci/plugins.lock
RUN curl -fsSL https://repo.maven.apache.org/maven2/io/qameta/allure/allure-commandline/2.34.1/allure-commandline-2.34.1.tgz \
    | tar xz -C /opt && ln -s /opt/allure-2.34.1/bin/allure /usr/local/bin/allure
USER jenkins
