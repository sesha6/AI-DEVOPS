pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    parameters {
        booleanParam(name: 'RUN_SONAR', defaultValue: false, description: 'Run SonarQube analysis (requires configured scanner and server)')
        booleanParam(name: 'RUN_OWASP', defaultValue: true, description: 'Run OWASP Dependency-Check (requires plugin and scanner data)')
        booleanParam(name: 'PUSH_TO_ECR', defaultValue: false, description: 'Build, scan and push images to ECR')
    }

    environment {
        AWS_REGION = 'ap-south-1'
        ECR_REGISTRY = 'YOUR_AWS_ACCOUNT_ID.dkr.ecr.ap-south-1.amazonaws.com'
        BACKEND_IMAGE = 'ai-helpdesk-backend'
        FRONTEND_IMAGE = 'ai-helpdesk-frontend'
        SONAR_PROJECT_KEY = 'ai-helpdesk-platform'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script { env.IMAGE_TAG = sh(script: 'git rev-parse --short=8 HEAD', returnStdout: true).trim() }
            }
        }

        stage('Backend unit tests') {
            steps {
                sh '''
                    docker run --rm \
                      -v "$WORKSPACE/backend:/app" -w /app \
                      python:3.12-slim sh -c \
                      "pip install --no-cache-dir -r requirements.txt && pytest -q"
                '''
            }
        }

        stage('Frontend build validation') {
            steps {
                sh '''
                    docker run --rm \
                      -v "$WORKSPACE/frontend:/app" -w /app \
                      node:22-alpine sh -c "npm install && npm run build"
                '''
            }
        }

        stage('SonarQube analysis') {
            when { expression { return params.RUN_SONAR } }
            steps {
                withSonarQubeEnv('sonarqube') {
                    sh '''
                        sonar-scanner \
                          -Dsonar.projectKey="$SONAR_PROJECT_KEY" \
                          -Dsonar.sources=backend/app,frontend/src \
                          -Dsonar.tests=backend/tests \
                          -Dsonar.python.coverage.reportPaths=coverage.xml
                    '''
                }
            }
        }

        stage('OWASP dependency scan') {
            when { expression { return params.RUN_OWASP } }
            steps {
                dependencyCheck additionalArguments: '--scan backend --format XML --out dependency-check-report', odcInstallation: 'OWASP-Dependency-Check'
                dependencyCheckPublisher pattern: 'dependency-check-report/dependency-check-report.xml'
            }
        }

        stage('Trivy filesystem scan') {
            steps {
                sh 'trivy fs --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed .'
            }
        }

        stage('Build and scan container images') {
            when { expression { return params.PUSH_TO_ECR } }
            steps {
                sh '''
                    docker build -t "$BACKEND_IMAGE:$IMAGE_TAG" ./backend
                    docker build -t "$FRONTEND_IMAGE:$IMAGE_TAG" ./frontend
                    trivy image --exit-code 1 --severity HIGH,CRITICAL "$BACKEND_IMAGE:$IMAGE_TAG"
                    trivy image --exit-code 1 --severity HIGH,CRITICAL "$FRONTEND_IMAGE:$IMAGE_TAG"
                '''
            }
        }

        stage('Push images to Amazon ECR') {
            when { expression { return params.PUSH_TO_ECR } }
            steps {
                sh '''
                    aws ecr get-login-password --region "$AWS_REGION" | \
                      docker login --username AWS --password-stdin "$ECR_REGISTRY"
                    docker tag "$BACKEND_IMAGE:$IMAGE_TAG" "$ECR_REGISTRY/$BACKEND_IMAGE:$IMAGE_TAG"
                    docker tag "$FRONTEND_IMAGE:$IMAGE_TAG" "$ECR_REGISTRY/$FRONTEND_IMAGE:$IMAGE_TAG"
                    docker push "$ECR_REGISTRY/$BACKEND_IMAGE:$IMAGE_TAG"
                    docker push "$ECR_REGISTRY/$FRONTEND_IMAGE:$IMAGE_TAG"
                '''
            }
        }

        stage('GitOps hand-off') {
            when { expression { return params.PUSH_TO_ECR } }
            steps {
                echo "Images published with tag ${IMAGE_TAG}. Update backend.image.tag and frontend.image.tag in helm/ai-helpdesk/values.yaml, then push the Git commit. Argo CD will detect the change and sync the EKS cluster."
            }
        }
    }

    post {
        always {
            echo "Build result: ${currentBuild.currentResult} | image tag: ${env.IMAGE_TAG ?: 'not built'}"
        }
    }
}
