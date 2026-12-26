# How to use Blank Integration

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Blank Integration brings no route and no component. The repository it creates holds a Maven project
that builds and starts as it is: its `pom.xml`, an `application.properties` and its manifest,
`.camel.json`. The routes are written in the Web IDE.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *Blank Integration*, or filter on the **RMIA** source, and select it.
3. In **Repo Configuration**, name the repository after what it will do in your company, then create. The Web IDE opens on it.
4. Add the first route in the Web IDE, in a file of `src/main/resources/routes` whose name ends in `.camel.yaml`. A file written elsewhere is ignored.
5. The Web IDE adds the dependency of each component to `pom.xml`, among the pending changes. Commit both files.

The repository is a copy, so later changes to the template do not reach it.

## Deploy it

The repository is deployed like any other, with a release, then **Deploy** in the environment chosen,
as the [Home](Home) page shows. Without a route it starts and does nothing. The properties, secrets and
storage it needs are those of the routes written in it.
