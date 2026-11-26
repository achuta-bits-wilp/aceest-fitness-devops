pipeline {
    agent { label 'aceest-linux' }
    options {
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 40, unit: 'MINUTES')
        skipDefaultCheckout()
    }
    triggers { pollSCM('H/2 * * * *') }
    parameters {
        booleanParam(name: 'PUBLISH_AND_DEPLOY', defaultValue: true,
                     description: 'Promote a passing build on this trusted SCM job')
    }
    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                checkout scm
                script {
                    env.RELEASE = readFile('VERSION').trim()
                    if (!(env.RELEASE ==~ /\d+\.\d+\.\d+/)) {
                        error('VERSION must contain three numeric components')
                    }
                    env.REVISION = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    env.TEST_IMAGE = "aceest-test:${env.REVISION.take(12)}-${env.BUILD_NUMBER}"
                    if (params.PUBLISH_AND_DEPLOY) {
                        if (!env.ACEEST_CONTEXT?.trim()) {
                            error('Set ACEEST_CONTEXT to the authorized Kubernetes context on the agent')
                        }
                        if (env.ACEEST_LAB_REGISTRY == 'true') {
                            if (env.ACEEST_CONTEXT != 'minikube' ||
                                env.ACEEST_REGISTRY_IMAGE != '192.168.49.1:5500/aceest-fitness') {
                                error('The local registry mode is limited to this isolated Minikube lab')
                            }
                        } else if (!env.ACEEST_REGISTRY_IMAGE ||
                            !(env.ACEEST_REGISTRY_IMAGE ==~ /[a-z0-9][a-z0-9_-]*\/[a-z0-9][a-z0-9._-]*/)) {
                            error('Set ACEEST_REGISTRY_IMAGE to the Docker Hub namespace/repository on the agent')
                        }
                        env.IMAGE_REF = "${env.ACEEST_REGISTRY_IMAGE}:${env.RELEASE}-${env.REVISION.take(12)}-${env.BUILD_NUMBER}"
                    }
                }
            }
        }
        stage('Build and test in Docker') {
            steps {
                sh 'bash ci/test-container.sh'
            }
            post {
                always {
                    junit testResults: 'evidence/test-results.xml', allowEmptyResults: true
                    archiveArtifacts artifacts: 'evidence/*.xml', allowEmptyArchive: true
                }
            }
        }
        stage('SonarQube quality gate') {
            steps {
                script {
                    def scanner = tool 'aceest-sonar-scanner'
                    int gateExit
                    withEnv(["PATH+SONAR_SCANNER=${scanner}/bin"]) {
                        withSonarQubeEnv('aceest-sonarqube') {
                            gateExit = sh(script: 'sonar-scanner -Dsonar.projectVersion="$RELEASE" -Dsonar.qualitygate.wait=true',
                                          returnStatus: true)
                        }
                    }
                    writeFile file: 'evidence/quality-gate.txt',
                              text: "Commit: ${env.REVISION}\nScanner exit: ${gateExit}\nStatus: ${gateExit == 0 ? 'PASSED' : 'NOT PASSED'}\n"
                    if (gateExit != 0) {
                        error('SonarQube did not report a passing quality gate. See the scanner log.')
                    }
                }
            }
        }
        stage('Build and publish release') {
            when { expression { params.PUBLISH_AND_DEPLOY } }
            steps {
                script {
                    if (env.ACEEST_LAB_REGISTRY == 'true') {
                        sh 'bash ci/publish.sh'
                    } else {
                        withCredentials([usernamePassword(credentialsId: 'aceest-dockerhub',
                            usernameVariable: 'DOCKERHUB_USERNAME', passwordVariable: 'DOCKERHUB_TOKEN')]) {
                            sh 'bash ci/publish.sh'
                        }
                    }
                }
            }
        }
        stage('Deploy and verify') {
            when { expression { params.PUBLISH_AND_DEPLOY } }
            steps {
                sh 'bash ci/deploy.sh'
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'evidence/*.txt', allowEmptyArchive: true, fingerprint: true
        }
    }
}
