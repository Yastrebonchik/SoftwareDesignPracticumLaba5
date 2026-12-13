import com.cloudbees.jenkins.plugins.sshcredentials.impl.BasicSSHUserPrivateKey
import com.cloudbees.plugins.credentials.CredentialsScope
import com.cloudbees.plugins.credentials.SystemCredentialsProvider
import com.cloudbees.plugins.credentials.domains.Domain
import com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl
import hudson.plugins.git.BranchSpec
import hudson.plugins.git.GitSCM
import hudson.plugins.git.UserRemoteConfig
import hudson.security.FullControlOnceLoggedInAuthorizationStrategy
import hudson.security.HudsonPrivateSecurityRealm
import hudson.util.Secret
import jenkins.model.Jenkins
import org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob

def j = Jenkins.get()
def secret = { name -> new File('/run/lab-secrets', name).text.trim() }
def realm = new HudsonPrivateSecurityRealm(false)
if (hudson.model.User.getById('lab-admin', false) == null) {
    realm.createAccount('lab-admin', secret('admin'))
}
j.setSecurityRealm(realm)
def access = new FullControlOnceLoggedInAuthorizationStrategy()
access.setAllowAnonymousRead(false)
j.setAuthorizationStrategy(access)
j.setNumExecutors(1)
j.save()

def store = SystemCredentialsProvider.getInstance().getStore()
def domain = Domain.global()
def scope = CredentialsScope.GLOBAL
def credentials = [
    new UsernamePasswordCredentialsImpl(scope, 'notes-nexus', 'Nexus notes-releases', 'notes-ci', secret('nexus')),
    new StringCredentialsImpl(scope, 'notes-sonar', 'SonarQube notes-api', Secret.fromString(secret('sonar'))),
    new StringCredentialsImpl(scope, 'notes-db', 'Notes database', Secret.fromString(secret('notes-db'))),
    new BasicSSHUserPrivateKey(scope, 'notes-ssh', 'notes',
        new BasicSSHUserPrivateKey.DirectEntryPrivateKeySource(secret('deploy-key') + '\n'), null, 'Lab 5 deployment')
]
credentials.each { cred ->
    def old = store.getCredentials(domain).find { it.id == cred.id }
    if (old) { store.updateCredentials(domain, old, cred) }
    else { store.addCredentials(domain, cred) }
}

['build', 'deploy'].each { kind ->
    def name = "notes-${kind}"
    def job = j.getItem(name) ?: j.createProject(WorkflowJob, name)
    def path = "ci/Jenkinsfile.${kind}"
    if (System.getenv('LAB_REPO')?.trim()) {
        def remote = new UserRemoteConfig(System.getenv('LAB_REPO'), null, null, null)
        def branch = new BranchSpec('*/' + System.getenv('LAB_BRANCH'))
        def scm = new GitSCM([remote], [branch], null, null, [])
        def definition = new CpsScmFlowDefinition(scm, path)
        definition.setLightweight(true)
        job.setDefinition(definition)
    } else {
        def script = new File('/run/lab-secrets/source', path).getText('UTF-8')
        job.setDefinition(new CpsFlowDefinition(script, true))
    }
    if (kind == 'deploy' && !job.getProperty(hudson.model.ParametersDefinitionProperty)) {
        job.addProperty(new hudson.model.ParametersDefinitionProperty(
            new hudson.model.StringParameterDefinition('RELEASE', '', 'Идентификатор версии из notes-build')))
    }
    job.save()
}
