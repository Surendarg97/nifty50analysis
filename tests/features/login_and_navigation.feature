Feature: User Login and Navigation
  As a user of the Nifty50 Heatmap application
  I want to authenticate with a token
  So that I can access the NIFTY 50 contribution page

  Scenario: Successful token login and navigation to NIFTY 50 Contribution
    Given I navigate to the application homepage at localhost:8501
    When I enter a random token in the input field
    And I press Enter to submit the token
    Then I should see the application main page
    When I click on the NIFTY 50 Contribution button
    Then I should be navigated to the NIFTY 50 Contribution page
    And the page title should contain "NIFTY50 Contribution"
