# Deploy with CloudFormation (CLI)

This document explains how to launch the API with **AWS CloudFormation** and the **AWS CLI**. The pages stay in the S3 bucket you create yourself. The template does not create that bucket.


## Prerequisites

You need the **AWS CLI** installed and configured with current AWS Academy Learner Lab credentials in the `[default]` profile.


## One-time setup

The instance downloads `deploy/userdata.sh` from GitHub, then clones that same repo. Both steps only work if the repo is a **public fork you own**, and `main` on that fork already contains your `REPO_URL`.

**Fork**

* On GitHub, open the class repository and choose **Fork**.
* Leave the repository name `tee-time-phase2`.
* The fork's address is `https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2`.

**Clone the fork**

From the directory where you keep projects:

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git
cd tee-time-phase2
git remote -v
```

`origin` must be your fork, not the class repository. If you already cloned the class repository, point `origin` at the fork and pull:

```bash
git remote set-url origin https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git
git remote -v
git pull origin main
```

**Set the repo the instance will clone**

Open `deploy/userdata.sh`. Near the top is:

```
REPO_URL="https://github.com/YOUR_GITHUB_USERNAME/tee-time-phase2.git"
```

Replace `YOUR_GITHUB_USERNAME` with your GitHub username. Do not change the repository name `tee-time-phase2`.

Commit that line and push it to `main` on your fork:

```bash
git add deploy/userdata.sh
git commit -m "set github account"
git push origin main
```

If `git push` is rejected, `git remote -v` is still pointing at a repository you cannot write to. Set `origin` to your fork and push again.

The fork must stay public. A private fork cannot be downloaded by the instance.


## Create the stack

CloudFormation defines a *stack* of AWS resources. For this application we need:

* A security group that allows SSH and HTTP
* The EC2 instance

The file `deploy/cloudformation.yaml` specifies those resources. MySQL is installed on that instance by the user-data script. It is not a separate AWS database.

From the root of your fork:

```bash
aws cloudformation create-stack \
  --stack-name tee-time \
  --template-body file://deploy/cloudformation.yaml \
  --parameters ParameterKey=GitHubUsername,ParameterValue=YOUR_GITHUB_USERNAME
```

Replace `YOUR_GITHUB_USERNAME` with the same GitHub username you put in `REPO_URL`. That name is the owner of the fork. The stack downloads `https://raw.githubusercontent.com/YOUR_GITHUB_USERNAME/tee-time-phase2/main/deploy/userdata.sh`.

Wait until the stack finished creating:

```bash
aws cloudformation wait stack-create-complete \
  --stack-name tee-time
```


## After the stack is complete

Read the public IP from the stack output:

```bash
aws cloudformation describe-stacks \
  --stack-name tee-time \
  --query 'Stacks[0].Outputs' \
  --output table
```

**CREATE_COMPLETE does not mean the app is ready.** User data still installs packages, clones the repo, starts MySQL, and starts the API. Wait a few minutes, then:

```bash
curl -s http://PUBLIC_IP/health
```

Or SSH with your Academy key and check `/var/log/cloud-init-output.log` if something failed.

```bash
ssh -i ~/.ssh/labsuser.pem ec2-user@PUBLIC_IP
```

The lab key is often named `labsuser.pem`. The instance login key pair is `vockey`.

If you use an Elastic IP for the semester, **associate it** with this instance in the EC2 console (or with the CLI) after the instance exists, then use that address instead of the ephemeral public IP.

The API listens on port 80. In `ui/config.js`, set `DEPLOY_URL` to `http://PUBLIC_IP` (or your Elastic IP hostname) with no port, then upload the pages as described in [Deploy the pages](deploy-s3.md).


## Delete the stack

Deleting the stack removes the EC2 instance and the security group. It does not release an Elastic IP you associated by hand, and it does not delete the website bucket.

**Console**

* Open **CloudFormation** in the same region where you created the stack.
* Select the stack named `tee-time`.
* Choose **Delete**.
* Confirm **Delete**.
* Wait until the stack disappears from the list, or until its status is `DELETE_COMPLETE`.

**Command line**

From any directory, with the same AWS credentials:

```bash
aws cloudformation delete-stack --stack-name tee-time
aws cloudformation wait stack-delete-complete --stack-name tee-time
```

The wait command finishes when the stack is gone. If delete fails, open the stack's **Events** tab in the console. The first event whose status is `DELETE_FAILED` names the resource that blocked it.
