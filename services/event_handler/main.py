from packages.dto.repo_config import repo_config

# we check the type of event we got
# two types of events we listen -> push and tag
# if its a push we check if its branch matches the monitoring branch by looking yml
# if yes we update the db
# if its a tag to PR we check if the tag matches the yml tag, also if the pr is raised to correct merge in monitoring branch or not

# also this finds coming hook's provider

# we might need to develop an extension for the authentication part

# this triggers one of the dispatchers -> label dispatcher, new code in main dispatcher and possibly newly adding to a repo dispatcher

# here once we read the configs from the yml we should transform that to an object to pass to downstream service

# this is actually where we recieve message from pub/sub
# there is a cloud functiion which listens the event and 
# pushes to pub/sub which then do a push to our workflow

# cloud function -> most important for the security reason, 
# should check if the request is actually coming from github/gitlab
# then the pub/sub is to safely handle the messages(we don't loose any hits)
# and pass that to our server

# for repo identification we use repo's id
# we remove owner section from data sent
